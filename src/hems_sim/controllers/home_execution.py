"""Conditional whole-home dispatch with immutable requests and observed branches."""
from dataclasses import dataclass
from math import isfinite

from hems_sim.diagnosis.joint_filter import digest
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomeAction, HomeHypothesis
from .home_contracts import HomeContract, EV_TOLERANCE_KWH
from .execution_log import DispatchId, next_branch
from .intervention import Operation, Stop, validate_structure
from .home_planning import admit, admit_physical


@dataclass(frozen=True)
class HomeDispatchRequest:
    episode_id: str
    origin_evidence_id: str
    episode_start: int
    opening: HomeObservation
    contract: HomeContract
    action: HomeAction
    hypothesis: HomeHypothesis
    forecast_issue_step: int
    pv_kwh: float
    load_kwh: float
    ev_minimum_kwh: float
    best_effort_reason: str | None = None

    def __post_init__(self):
        if (not all(isinstance(value, str) and value.strip() for value in (self.episode_id, self.origin_evidence_id))
                or not isinstance(self.opening, HomeObservation) or not isinstance(self.contract, HomeContract)
                or not isinstance(self.action, HomeAction) or not isinstance(self.hypothesis, HomeHypothesis)
                or type(self.episode_start) is not int or not 0 <= self.episode_start <= self.opening.step):
            raise ValueError('Invalid home dispatch request')


@dataclass(frozen=True)
class BoundHomePlan:
    episode_id: str
    plan_id: str
    plan: object
    contract: HomeContract
    episode_start: int


@dataclass(frozen=True)
class Admission:
    prediction: object
    authority: tuple[str, ...]


def execute(log, plan, request, twin, *, allowed_actions, deliver):
    """Return status and dispatch ID; never infer execution from a lost reply."""
    cutoff = request.opening.step
    reason = validate_structure(plan, episode_id=request.episode_id, preference_version=request.contract.version,
                                evidence_id=request.origin_evidence_id, cutoff=cutoff)
    if reason:
        return reason, None
    if (type(request.forecast_issue_step) is not int or request.forecast_issue_step != cutoff
            or not all(isfinite(v) for v in (request.pv_kwh, request.load_kwh, request.ev_minimum_kwh))):
        return 'stale_or_invalid_forecast', None
    if not allowed_actions <= {'hvac', 'battery', 'ev'}:
        return 'invalid_actuator_authority', None
    log.bind_plan(BoundHomePlan(plan.episode_id, plan.plan_id, plan, request.contract, request.episode_start))
    steps = {step.step_id: step for step in plan.steps}
    step = plan.steps[0]
    while True:
        key = DispatchId(request.episode_id, plan.plan_id, step.step_id)
        status = log.status(key)
        if status is None:
            break
        target = next_branch(step, status)
        if target is None:
            if not log.request_matches(key, request):
                return 'dispatch_request_mismatch', key
            return status, key
        if isinstance(target, Stop):
            return target.value, key
        previous = log.cutoff(key)
        if status != 'rejected' and (previous is None or cutoff < previous + 1):
            return 'observation_boundary_mismatch', key
        step = steps[target]
    if step.operation is not Operation.RESCHEDULE:
        return 'unsupported_dispatch_step', None
    if step is plan.steps[0] and request.origin_evidence_id != digest(request.opening):
        return 'stale_opening_evidence', None
    prediction = twin.predict(request.opening, request.action, request.hypothesis,
                              pv_kwh=request.pv_kwh, load_kwh=request.load_kwh)
    options = dict(allowed_actions=allowed_actions)
    if request.best_effort_reason is None:
        minimum = request.ev_minimum_kwh
        if cutoff - request.episode_start + 1 in request.contract.ev_deadlines:
            minimum = max(minimum, request.contract.ev_target_soc * twin.nominal['ev_battery']['capacity'])
        reason = admit(request.opening, request.action, prediction, request.contract, twin.nominal,
                       ev_minimum_kwh=minimum, **options)
    elif not isinstance(request.best_effort_reason, str) or not request.best_effort_reason.strip():
        reason = 'missing_fallback_reason'
    else:
        # Does not relax or mark the original service requirements as fulfilled.
        reason = admit_physical(request.opening, request.action, prediction, request.contract, twin.nominal, **options)
    if reason:
        return reason, None
    payload = digest(request) + ':' + digest(Admission(prediction, tuple(sorted(allowed_actions))))
    status = log.claim(key, payload, cutoff=cutoff)
    if status != 'claimed':
        return status, key
    try:
        acknowledgement = deliver(key, request.action)
    except (OSError, TimeoutError):
        return 'reconciliation_required', key
    if acknowledgement not in ('accepted', 'rejected'):
        return 'reconciliation_required', key
    log.acknowledge(key, acknowledgement)
    return acknowledgement, key


def verify(log, key, request, settled, *, ev_capacity_kwh=None):
    """ev_capacity_kwh: when given, the EV deadline uses the shared kWh tolerance
    (EV_TOLERANCE_KWH); without it, the historical 1e-5 state-of-charge tolerance."""
    if not log.request_matches(key, request):
        return 'verification_request_mismatch'
    if settled.step != request.opening.step + 1 or settled.meter_source_step != request.opening.step:
        return 'observation_boundary_mismatch'
    meters = dict(settled.meters)
    contract = request.contract
    if 'grid_kwh' not in meters or 'settled_temperature_c' not in meters:
        return 'awaiting_observation'
    due = settled.step - request.episode_start in contract.ev_deadlines
    soc_tolerance = EV_TOLERANCE_KWH / ev_capacity_kwh if ev_capacity_kwh else 1e-5
    if due and 'ev_end_soc' not in meters:
        return 'awaiting_observation'
    physical = (contract.battery_min_soc - 1e-5 <= settled.battery_soc <= contract.battery_max_soc + 1e-5
                and (not settled.ev_connected or 0 <= settled.ev_soc <= 1 + 1e-5)
                and (contract.import_limit_kw is None or meters['grid_kwh'] <= contract.import_limit_kw + 1e-5))
    success = (physical and contract.comfort_loss(meters['settled_temperature_c']) <= 1e-5
               and (not due or contract.ev_target_soc - soc_tolerance <= meters['ev_end_soc'] <= 1 + 1e-5))
    outcome = 'verified' if success else 'failed_verification'
    log.verify(key, outcome)
    return outcome
