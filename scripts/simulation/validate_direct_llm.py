"""Verify direct scheduling offline, or send one synthetic live smoke request."""

import argparse
import io
import json
import os
import sys
from dataclasses import asdict, replace
from getpass import getpass
from http.client import IncompleteRead
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.direct_llm import METHOD_ID, POWER_FIELDS, PROMPT_VERSION, ModelReply, ProviderError, schedule
from hems_sim.controllers.model_settings import MODEL_KEY_VAR, load_gapgpt_settings, load_project_model_key
from hems_sim.controllers.mpc import Interval, Request
from hems_sim.controllers.rule_based import CHARGER, HVAC
from hems_sim.simulation.environment import ROOT
from validate_mpc import MODEL, pilot


def fixture(*, mixed_hvac_ev=False):
    first = Interval(10, 23, 0, 0, 0.2, hvac_allowed=False, battery_allowed=False, ev_connected=True)
    second = replace(first, step=11, import_price=0.5)
    if mixed_hvac_ev:
        first = replace(first, outdoor_c=13, hvac_allowed=True)
    return Request(10, 1, 'synthetic-fixture', 10, replace(MODEL, ev_efficiency=1.0), 23, 0, 10,
                   (first, second), ((22.5, 23.5),) * 3, 12, 15)


def scripted(_system, message):
    """Propose a greedy EV-only schedule for the test harness without invoking a solver."""
    data = json.loads(message)
    request = data['request']
    assert set(request) == {
        'step', 'preference_version', 'forecast_version', 'forecast_issue_step', 'model',
        'temperature_c', 'battery_energy_kwh', 'ev_energy_kwh', 'intervals',
        'comfort', 'ev_deadline', 'ev_target_kwh',
    }
    model = request['model']
    needed = max(0, request['ev_target_kwh'] - request['ev_energy_kwh'])
    rows = []
    for interval in request['intervals']:
        power = min(model['ev_kw'], needed / model['ev_efficiency']) if interval['ev_connected'] else 0
        needed = max(0, needed - power * model['ev_efficiency'])
        rows.append(dict.fromkeys(POWER_FIELDS, 0.0) | {'step': interval['step'], 'ev_kw': power})
    return ModelReply(json.dumps(dict(request_id=data['request_id'], schedule=rows)), 'scripted-fixture', 100, 50)


def adjust(change):
    def reply(system, message):
        response = scripted(system, message)
        data = json.loads(response.content)
        change(data)
        return replace(response, content=json.dumps(data))
    return reply


def failing_provider(*_):
    raise ProviderError('Synthetic timeout')


def checks():
    request = fixture()
    valid = schedule(request, scripted)
    assert valid.plan.status == 'proposed' and not valid.fallback_reason
    assert valid.commands[CHARGER] == 5 / 7.2 and valid.plan.cost == 1
    assert (valid.input_tokens, valid.output_tokens) == (100, 50)

    def fenced(system, message):
        reply = scripted(system, message)
        return replace(reply, content=f'```json\n{reply.content}\n```')

    assert schedule(request, fenced).plan == valid.plan

    mixed = fixture(mixed_hvac_ev=True)
    assert schedule(mixed, scripted).fallback_reason == 'predicted comfort violation'
    def joint_reply(system, message):
        thermal_check = json.loads(message)['first_interval_thermal_check']
        assert isclose(thermal_check['passive_temperature_c'], 22.2)
        assert thermal_check['ending_band_c'] == [22.5, 23.5]
        return adjust(lambda data: data['schedule'][0].update(heating_kw=0.8))(system, message)

    both = schedule(mixed, joint_reply)
    assert not both.fallback_reason and both.commands[HVAC] > 0 and both.commands[CHARGER] > 0

    cases = {
        'extra private field': (adjust(lambda data: data.update(true_events=[])), 'invalid_output'),
        'wrong request': (adjust(lambda data: data.update(request_id='old')), 'invalid_output'),
        'partial horizon': (adjust(lambda data: data['schedule'].pop()), 'invalid_output'),
        'wrong interval': (adjust(lambda data: data['schedule'][0].update(step=11)), 'invalid_output'),
        'nonfinite power': (adjust(lambda data: data['schedule'][0].update(ev_kw=float('nan'))), 'invalid_output'),
        'nonfinite derived balance': (adjust(lambda data: data['schedule'][0].update(heating_kw=1e308,
                                                                                   charge_kw=1e308)),
                                    'invalid_output'),
        'unauthorized HVAC': (adjust(lambda data: data['schedule'][0].update(heating_kw=1)), 'rejected'),
        'power beyond rating': (adjust(lambda data: data['schedule'][0].update(ev_kw=8)), 'rejected'),
        'missed deadline': (adjust(lambda data: data['schedule'][0].update(ev_kw=0)), 'rejected'),
        'model abstention': (adjust(lambda data: data.update(schedule=None)), 'abstained'),
        'provider failure': (failing_provider, 'provider_failure'),
    }
    for name, (provider, expected) in cases.items():
        result = schedule(request, provider)
        assert result.plan.status == expected and not any(result.commands.values()), (name, result)

    with patch.object(ChatEndpoint, '__call__', side_effect=AssertionError('Unexpected provider call')):
        provider = ChatEndpoint('https://example.invalid/v1', 'fixture')
        assert schedule(replace(request, ev_deadline=13), provider).plan.status == 'needs_lookahead'
        assert schedule(replace(request, temperature_c=20), provider).plan.status == 'current_violation'

    def mock_http(http_request, *, timeout):
        assert http_request.full_url == 'https://example.invalid/v1/chat/completions'
        assert http_request.get_header('Authorization') == 'Bearer fixture-key'
        data = json.loads(http_request.data)
        assert data['model'] == 'fixture' and timeout == 45
        response = scripted(*[message['content'] for message in data['messages']])
        return io.BytesIO(json.dumps(dict(
            model='fixture-response', choices=[dict(message=dict(content=response.content), finish_reason='stop')],
            usage=dict(prompt_tokens=17, completion_tokens=8),
        )).encode())

    provider = ChatEndpoint('https://example.invalid/v1', 'fixture', api_key='fixture-key')
    with patch.object(provider._opener, 'open', side_effect=mock_http):
        decision = schedule(request, provider)
        assert not decision.fallback_reason and decision.model == 'fixture-response'
        assert (decision.input_tokens, decision.output_tokens) == (17, 8)
    def mock_responses(http_request, *, timeout):
        assert http_request.full_url == 'https://api.gapgpt.ir/v1/responses'
        data = json.loads(http_request.data)
        assert data['model'] == 'gapgpt-qwen-3.6' and data['store'] is False and timeout == 45
        response = scripted(data['instructions'], data['input'])
        return io.BytesIO(json.dumps(dict(
            status='completed', model=data['model'], usage=dict(input_tokens=17, output_tokens=8),
            output=[dict(type='reasoning'), dict(type='message', role='assistant',
                                                content=[dict(type='output_text', text=response.content)])],
        )).encode())

    settings = load_gapgpt_settings()
    provider = ChatEndpoint(settings.base_url, settings.model, protocol=settings.protocol)
    with patch.object(provider._opener, 'open', side_effect=mock_responses):
        decision = schedule(request, provider)
        assert not decision.fallback_reason and decision.model == 'gapgpt-qwen-3.6'
        assert (decision.input_tokens, decision.output_tokens) == (17, 8)
    with patch.object(provider._opener, 'open', side_effect=IncompleteRead(b'partial response', 20)):
        decision = schedule(request, provider)
        assert decision.plan.status == 'provider_failure' and not any(decision.commands.values())

    def mock_short_body(http_request, *, timeout):
        response = mock_responses(http_request, timeout=timeout)
        response.length = response.getbuffer().nbytes + 20
        return response

    with patch.object(provider._opener, 'open', side_effect=mock_short_body):
        decision = schedule(request, provider)
        assert decision.plan.status == 'provider_failure' and not any(decision.commands.values())
    with TemporaryDirectory(dir=ROOT / 'reports/setup') as directory:
        root = Path(directory)
        path = root / '.env'
        with patch.dict(os.environ, {MODEL_KEY_VAR: 'fixture-process-key'}):
            assert load_project_model_key(root) is None
            path.write_text(f'# Local credentials\n{MODEL_KEY_VAR}=\n', encoding='utf-8')
            assert load_project_model_key(root) is None
            path.write_text(f'{MODEL_KEY_VAR}="fixture-project-key"\n', encoding='utf-8')
            assert load_project_model_key(root) == 'fixture-project-key'
            path.write_text(f'{MODEL_KEY_VAR}=fixture-updated-key\n', encoding='utf-8')
            assert load_project_model_key(root) == 'fixture-updated-key'
    return ['valid schedule', 'single fenced JSON reply', 'joint HVAC and EV fixture', *cases, 'insufficient lookahead', 'current violation', 'Chat adapter',
            'Responses adapter', 'truncated HTTP response', 'project-local credential selection']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Make one model request with synthetic data')
    parser.add_argument('--gapgpt', action='store_true', help='Use the GapGPT Qwen 3.6 Responses endpoint')
    parser.add_argument('--prompt-key', action='store_true', help='Read the key from a hidden terminal prompt')
    parser.add_argument('--mixed-hvac-ev', action='store_true', help='Use a synthetic request requiring heat and EV charging')
    args = parser.parse_args()
    if args.mixed_hvac_ev and not args.live:
        parser.error('--mixed-hvac-ev requires --live; the offline checks always cover the mixed fixture')
    output = ROOT / 'reports/setup'
    if args.live:
        if args.gapgpt:
            settings = load_gapgpt_settings()
            base_url, model, protocol = settings.base_url, settings.model, settings.protocol
        else:
            base_url, model = os.environ['HEMS_LLM_BASE_URL'], os.environ['HEMS_LLM_MODEL']
            protocol = os.environ.get('HEMS_LLM_PROTOCOL', 'chat')
        if args.prompt_key and not sys.stdin.isatty():
            parser.error('--prompt-key requires an interactive terminal')
        if args.prompt_key:
            api_key = getpass('Model API key: ')
        elif args.gapgpt:
            try:
                api_key = load_project_model_key()
            except ValueError as error:
                parser.error(str(error))
        else:
            api_key = os.environ.get(MODEL_KEY_VAR)
        if args.gapgpt and not api_key:
            parser.error(f'Set {MODEL_KEY_VAR} in the project .env file, or use --prompt-key for one run')
        provider = ChatEndpoint(base_url, model, api_key=api_key, protocol=protocol)
        decision = schedule(fixture(mixed_hvac_ev=args.mixed_hvac_ev), provider)
        report = dict(method=METHOD_ID, mode='live synthetic smoke', prompt_version=PROMPT_VERSION,
                      fixture='hvac-and-ev' if args.mixed_hvac_ev else 'ev-only',
                      requested_model=model, protocol=protocol, **asdict(decision))
        path = output / ('direct_llm_live_hvac_ev_smoke.json' if args.mixed_hvac_ev else 'direct_llm_live_smoke.json')
        print(decision.fallback_reason or f'{decision.plan.status}: validated schedule', flush=True)
    else:
        passed = checks()
        with patch('validate_mpc.solve', side_effect=AssertionError('Direct scheduler invoked optimizer')):
            rows = pilot(0, scheduler=lambda request: schedule(request, scripted))
        assert all(not row['scheduling']['fallback_reason'] for row in rows)
        soc = rows[-1]['actual_ev_kwh'] / MODEL.ev_kwh
        assert soc >= 0.8
        report = dict(method=METHOD_ID, mode='scripted provider', status='PASS', checks=passed,
                      prompt_version=PROMPT_VERSION,
                      simulator_intervals=32, scheduled_intervals=len(rows), deadline_soc=soc, rows=rows)
        path = output / 'direct_llm_development_validation.json'
        print(f'PASS {len(passed)} offline checks, {len(rows)} decisions, deadline SOC {soc:.4f}')
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    if args.live and decision.fallback_reason:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
