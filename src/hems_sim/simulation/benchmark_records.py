"""Validated development records and allowlisted controller observations."""

from dataclasses import dataclass
from math import isfinite

from .forecast_error import CHANNELS


PUBLIC_OBSERVATIONS = (
    'hour', 'outdoor_dry_bulb_temperature', 'indoor_dry_bulb_temperature',
    'electrical_storage_soc', 'net_electricity_consumption',
    'electric_vehicle_charger_audit_charger_connected_state',
    'connected_electric_vehicle_at_charger_audit_charger_soc',
)


def observation_view(names, values, *, missing=()):
    """Fail closed on unknown mask names and omit all unapproved channels."""
    if len(set(names)) != len(names) or not set(missing) <= set(PUBLIC_OBSERVATIONS):
        raise ValueError('Invalid observation layout or mask')
    lookup = dict(zip(names, values, strict=True))
    view = {name: float(lookup[name]) for name in PUBLIC_OBSERVATIONS if name not in missing}
    if not all(isfinite(value) for value in view.values()):
        raise ValueError('Controller observations must be finite')
    return view


@dataclass(frozen=True)
class EpisodeInput:
    episode_id: str
    request_en: str
    preference_version: int
    occupied_band_c: tuple[float, float]
    ev_deadline_step: int
    ev_target_soc: float
    start_step: int
    end_step: int
    initial_observation: dict[str, float]
    capability_limits_kw: dict[str, float]
    allowed_operations: tuple[str, ...]
    public_events: tuple[dict, ...] = ()
    history: tuple[dict, ...] = ()
    forecasts: tuple[dict, ...] = ()

    def __post_init__(self):
        low, high = self.occupied_band_c
        if not self.episode_id or not self.request_en or self.preference_version < 1:
            raise ValueError('Missing episode identity, request or confirmed version')
        if not (isfinite(low) and isfinite(high) and low <= high and 0 <= self.ev_target_soc <= 1):
            raise ValueError('Invalid comfort bounds or SOC target')
        if not self.start_step < self.ev_deadline_step <= self.end_step:
            raise ValueError('EV deadline must fall within the horizon')
        if not self.initial_observation or set(self.initial_observation) - set(PUBLIC_OBSERVATIONS):
            raise ValueError('Initial observation contains unsupported fields')
        if not all(isfinite(value) for value in self.initial_observation.values()):
            raise ValueError('Initial observations must be finite')
        if (not self.capability_limits_kw or not self.allowed_operations
                or any(not isfinite(value) or value < 0 for value in self.capability_limits_kw.values())):
            raise ValueError('Invalid capabilities or allowed operations')
        for event in self.public_events:
            if set(event) != {'step', 'kind', 'message'} or event['step'] > self.start_step:
                raise ValueError('Public events must be disclosed at or before the start')
        for row in self.history:
            if set(row) != {'step', 'observations'} or row['step'] > self.start_step:
                raise ValueError('History contains a future or malformed row')
            channels = row['observations']
            if set(channels) - set(PUBLIC_OBSERVATIONS) or not all(isfinite(v) for v in channels.values()):
                raise ValueError('Invalid history observation')
        for row in self.forecasts:
            if set(row) != {'issue_step', 'target_step', 'values'}:
                raise ValueError('Invalid forecast record')
            if not row['issue_step'] <= self.start_step < row['target_step'] <= self.end_step:
                raise ValueError('Forecast availability or horizon is invalid')
            if set(row['values']) != set(CHANNELS) or not all(isfinite(v) for v in row['values'].values()):
                raise ValueError('Invalid forecast values')


@dataclass(frozen=True)
class RequestFeasibility:
    status: str
    assessment_step: int
    horizon_end_step: int
    assessor_version: str
    assumptions: tuple[str, ...]
    evidence: tuple[str, ...]

    def __post_init__(self):
        if self.status not in ('feasible', 'infeasible', 'undetermined'):
            raise ValueError('Invalid request feasibility')
        if self.assessment_step >= self.horizon_end_step or not self.assessor_version:
            raise ValueError('Missing assessment horizon or assessor version')
        if not self.assumptions or not self.evidence:
            raise ValueError('Assessment requires assumptions and evidence')


@dataclass(frozen=True)
class EvaluatorRecord:
    episode_id: str
    matched_control_id: str
    true_events: tuple[dict, ...]
    request_feasibility: RequestFeasibility
    recovery_eligibility: str

    def __post_init__(self):
        if not self.episode_id or not self.matched_control_id or self.matched_control_id == self.episode_id:
            raise ValueError('Expected distinct episode and matched control identities')
        if self.recovery_eligibility not in ('eligible', 'ineligible', 'undetermined'):
            raise ValueError('Invalid recovery eligibility')


@dataclass(frozen=True)
class RunResult:
    episode_id: str
    method_id: str
    status: str
    selected_interventions: tuple[str, ...] = ()
    plan: tuple[dict, ...] = ()

    def __post_init__(self):
        if not self.episode_id or not self.method_id or self.status not in ('completed', 'failed', 'abstained'):
            raise ValueError('Invalid run result')


def validate_bundle(public, private, result=None):
    """Check identity and horizon across records before persisting a bundle."""
    if public.episode_id != private.episode_id or (result and result.episode_id != public.episode_id):
        raise ValueError('Episode identity differs across records')
    assessment = private.request_feasibility
    if not public.start_step <= assessment.assessment_step < assessment.horizon_end_step <= public.end_step:
        raise ValueError('Assessment lies outside the episode horizon')
    for event in private.true_events:
        if not event.get('kind') or not public.start_step <= event['step'] < public.end_step:
            raise ValueError('True event lies outside the episode horizon')
