"""Local FastAPI entry point. Authentication is required for all run records."""

from dataclasses import asdict
from hmac import compare_digest
import os
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator
from psycopg import Error as DatabaseError

from hems_sim.paths import ROOT
from hems_sim.diagnosis.graph_metadata import public_graph
from .queue import PostgresQueue, QueueConflict
from .preferences import preview
from .model_profiles import check_gapgpt, gapgpt_profile, profile_version

Condition = Literal['none', 'timeout', 'malformed', 'disagree', 'revoked', 'missing', 'no_delivery',
                    'lost_acknowledgement', 'stale_evidence', 'invalid_schedule', 'diagnostic_abstention']


class Preference(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ev_gain_kwh: Annotated[float, Field(strict=True, ge=.1, le=1)]
    confirmed: bool = Field(strict=True)
    relaxation_confirmed: bool = Field(default=False, strict=True)

    @model_validator(mode='after')
    def check_relaxation(self):
        if not self.confirmed:
            raise ValueError('Explicit preference confirmation is required')
        if self.ev_gain_kwh < .5 and not self.relaxation_confirmed:
            raise ValueError('Explicit relaxation approval is required')
        return self


class PreferenceText(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: Annotated[str, Field(min_length=1, max_length=500)]


class Manifest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    fixture: Literal['isolated_ev_v1'] = 'isolated_ev_v1'
    contract_version: Literal['hems-agent-contract-v1'] = 'hems-agent-contract-v1'
    topology: Literal['centralized', 'hierarchical', 'decentralized'] = 'hierarchical'
    condition: Condition = 'none'
    call_budget: Annotated[int, Field(strict=True, ge=0, le=5)] = 5
    preference: Preference | None = None
    require_approval: bool = Field(default=False, strict=True)
    variant: Literal['core', 'single_action'] = 'core'
    provider: Literal['scripted', 'gapgpt'] = 'scripted'

    @model_validator(mode='after')
    def check_compatible_variant(self):
        if self.variant == 'single_action' and self.condition == 'disagree':
            raise ValueError('Peer disagreement requires multiple offered interventions')
        if self.provider == 'gapgpt' and self.condition != 'none':
            raise ValueError('Failure injection requires the scripted provider')
        return self


class StoredManifest(Manifest):
    provider_profile: dict | None = None


def create_app(queue, token, dashboard_root=None):
    if not isinstance(token, str) or len(token) < 24 or not token.isascii():
        raise ValueError('Configure a strong ASCII HEMS_PLATFORM_TOKEN')
    app = FastAPI(title='HEMS development platform')

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, error):
        fields = [dict(path=item['loc'], type=item['type']) for item in error.errors()]
        return JSONResponse(status_code=422, content={'detail': fields})

    def authorize(header):
        expected = ('Bearer ' + token).encode('ascii')
        if not compare_digest((header or '').encode('utf-8'), expected):
            raise HTTPException(status_code=401, detail='Valid runtime access token required')

    @app.get('/health')
    def health():
        try:
            queue.ready()
        except DatabaseError:
            raise HTTPException(status_code=503, detail='Runtime database not ready') from None
        return {'status': 'ok'}

    @app.get('/causal-graph')
    def graph(authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        return asdict(public_graph())

    @app.post('/preferences/preview')
    def preview_preference(request: PreferenceText, authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        return preview(request.text)

    @app.get('/comparisons')
    def comparisons(condition: Condition = 'none', authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        return {'fixture': 'isolated_ev_v1', 'condition': condition, 'call_budget': 5,
                'ev_gain_kwh': .5, 'cohorts': queue.comparison(condition)}

    @app.get('/model-profiles')
    def profiles(authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        try:
            profile = gapgpt_profile()
        except (OSError, TypeError, ValueError):
            raise HTTPException(status_code=503, detail='Model profile is unavailable') from None
        return {'scripted': {'version': 'scripted-citylearn-ev-v1'},
                'gapgpt': {'model': profile['model'], 'protocol': profile['protocol'],
                           'timeout_seconds': profile['timeout_seconds'], 'fallback': profile['fallback'],
                           'version': profile_version(profile)},
                'jev': {'status': 'unconfigured'}}

    @app.post('/model-profiles/gapgpt/check')
    def check_model(authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        return {'status': check_gapgpt()}

    @app.post('/runs', status_code=202)
    def create_run(manifest: Manifest, idempotency_key: Annotated[str, Header(min_length=8, max_length=128)],
                   authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        record = manifest.model_dump()
        if manifest.provider == 'gapgpt':
            try:
                profile = gapgpt_profile()
            except (OSError, TypeError, ValueError):
                raise HTTPException(status_code=503, detail='Model profile is unavailable') from None
            record['provider_profile'] = {'version': profile_version(profile), 'settings': profile}
        try:
            return queue.enqueue(idempotency_key, record, normalize=lambda saved: StoredManifest.model_validate(
                saved).model_dump(exclude_none=True))
        except QueueConflict:
            raise HTTPException(status_code=409, detail='Idempotency key is already in use') from None

    @app.get('/runs/{run_id}')
    def get_run(run_id: str, authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        result = queue.read(run_id)
        if result is None:
            raise HTTPException(status_code=404, detail='Unknown run')
        return result

    @app.post('/runs/{run_id}/cancel')
    def cancel(run_id: str, authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        if not queue.cancel(run_id):
            raise HTTPException(status_code=409, detail='Only pending or running jobs can be cancelled')
        return queue.read(run_id)

    @app.post('/runs/{run_id}/approve')
    def approve(run_id: str, authorization: Annotated[str | None, Header()] = None):
        authorize(authorization)
        if not queue.approve(run_id):
            raise HTTPException(status_code=409, detail='Run is not awaiting approval')
        return queue.read(run_id)

    if dashboard_root is not None:
        app.mount('/dashboard', StaticFiles(directory=dashboard_root, html=True), name='dashboard')
    return app


def configured_app():
    queue = PostgresQueue(os.environ['HEMS_PLATFORM_DSN'])
    dashboard = ROOT / 'platform/web/dist'
    return create_app(queue, os.environ['HEMS_PLATFORM_TOKEN'], dashboard if dashboard.is_dir() else None)
