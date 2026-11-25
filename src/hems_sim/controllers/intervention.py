"""Typed conditional intervention plans and last-mile dispatch checks."""

from dataclasses import dataclass
from enum import Enum
from math import fsum, isfinite

from .mpc import Plan, Request
from .mpc_validation import first_command
from .rule_based import ACTION_NAMES


class Operation(str, Enum):
    RESCHEDULE = 'reschedule'
    CLARIFY = 'clarify'
    PROPOSE_MODEL_CANDIDATE = 'propose_model_candidate'


class Stop(str, Enum):
    VERIFY = 'verify'
    ESCALATE = 'escalate'
    REPLAN = 'replan'


@dataclass(frozen=True)
class OperationContract:
    permission: str
    precondition: str
    side_effect: str


OPERATION_CONTRACTS = {
    Operation.RESCHEDULE: OperationContract(
        'actuator_authority', 'fresh validated schedule under the confirmed contract', 'simulator command'),
    Operation.CLARIFY: OperationContract(
        'resident_confirmation', 'unresolved request or infeasible confirmed requirements', 'confirmation request'),
    Operation.PROPOSE_MODEL_CANDIDATE: OperationContract(
        'isolated_candidate_fit', 'eligible versioned calibration evidence', 'inactive candidate record'),
}


@dataclass(frozen=True)
class Step:
    step_id: str
    operation: Operation
    on_success: str | Stop
    on_failure: str | Stop


@dataclass(frozen=True)
class InterventionPlan:
    plan_id: str
    episode_id: str
    preference_version: int
    evidence_id: str
    issued_step: int
    expires_step: int
    steps: tuple[Step, ...]


def plan_from_record(record):
    """Decode the JSON-compatible conditional plan contract without coercing IDs."""
    try:
        fields = dict(record)
        encoded = fields.pop('steps')
        if not isinstance(encoded, list):
            raise ValueError('Expected an array of steps')

        def branch(value):
            return Stop(value) if isinstance(value, str) and value in {stop.value for stop in Stop} else value

        steps = tuple(Step(**(row | {'operation': Operation(row['operation']),
                                    'on_success': branch(row['on_success']),
                                    'on_failure': branch(row['on_failure'])})) for row in encoded)
        return InterventionPlan(steps=steps, **fields)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('Invalid intervention plan record') from error


def validate_structure(plan, *, episode_id, preference_version, evidence_id, cutoff):
    if (not isinstance(plan, InterventionPlan)
            or not all(isinstance(value, str) and value.strip()
                       for value in (plan.plan_id, plan.episode_id, plan.evidence_id))
            or type(plan.preference_version) is not int or plan.preference_version < 1
            or not isinstance(plan.steps, tuple) or not plan.steps
            or not all(isinstance(step, Step) and isinstance(step.step_id, str) and step.step_id.strip()
                       for step in plan.steps)):
        return 'missing_plan_fields'
    if (plan.episode_id, plan.preference_version, plan.evidence_id) != (episode_id, preference_version, evidence_id):
        return 'stale_plan_binding'
    if (type(plan.issued_step) is not int or type(plan.expires_step) is not int or type(cutoff) is not int
            or not 0 <= plan.issued_step <= cutoff <= plan.expires_step):
        return 'invalid_plan_window'
    positions = {step.step_id: i for i, step in enumerate(plan.steps)}
    if len(positions) != len(plan.steps):
        return 'duplicate_or_empty_step'
    if positions.keys() & {stop.value for stop in Stop}:
        return 'reserved_step_id'
    reachable = {plan.steps[0].step_id}
    for index, step in enumerate(plan.steps):
        if not isinstance(step.operation, Operation):
            return 'unsupported_operation'
        for target in (step.on_success, step.on_failure):
            if isinstance(target, Stop):
                continue
            if not isinstance(target, str) or target not in positions:
                return 'dangling_branch'
            if positions[target] <= index:
                return 'non_forward_branch'
            if step.step_id in reachable:
                reachable.add(target)
    return '' if len(reachable) == len(positions) else 'unreachable_step'


def authorize_dispatch(request: Request, schedule: Plan, *, allowed_actions: frozenset[str]):
    """Apply numerical validation, then enforce current actuator authority."""
    fallback = dict.fromkeys(ACTION_NAMES, 0.0)
    if not allowed_actions <= set(ACTION_NAMES):
        return fallback, 'invalid_actuator_authority'
    commands, reason = first_command(request, schedule)
    if reason:
        return fallback, reason
    if any(value != 0 and name not in allowed_actions for name, value in commands.items()):
        return fallback, 'actuator_authority_denied'
    return commands, ''


@dataclass(frozen=True)
class Outcome:
    deadline_shortfall_kwh: float
    comfort_degree_hours: float
    energy_cost: float

    def vector(self):
        return self.deadline_shortfall_kwh, self.comfort_degree_hours, self.energy_cost


@dataclass(frozen=True)
class CandidateLoss:
    candidate_id: str
    outcomes: tuple[Outcome, ...]
    admissible: bool


def rank_candidates(candidates, probabilities, *, objective):
    """Rank admitted candidates over a common, ordered hypothesis set."""
    if (objective not in ('expected', 'robust') or not probabilities
            or any(not isfinite(p) or p < 0 for p in probabilities)
            or abs(sum(probabilities) - 1) > 1e-12):
        raise ValueError('Invalid planning objective or hypothesis probabilities')
    if len({item.candidate_id for item in candidates}) != len(candidates):
        raise ValueError('Candidate IDs must be distinct')
    ranking = []
    for candidate in candidates:
        if not candidate.admissible:
            continue
        vectors = tuple(outcome.vector() for outcome in candidate.outcomes)
        if (len(vectors) != len(probabilities)
                or any(not all(isfinite(value) for value in vector) or min(vector[:2]) < 0
                       for vector in vectors)):
            raise ValueError('Expected finite outcomes and nonnegative service losses')
        columns = tuple(zip(*vectors, strict=True))
        if objective == 'expected':
            loss = tuple(fsum(p * value for p, value in zip(probabilities, column, strict=True)) for column in columns)
        else:
            loss = tuple(max(value for p, value in zip(probabilities, column, strict=True) if p > 0)
                         for column in columns)
        ranking.append((loss, candidate.candidate_id))
    return tuple(candidate_id for _, candidate_id in sorted(ranking))


class Variant(str, Enum):
    CORE = 'core'
    DIAGNOSIS_FREE = 'diagnosis_free'
    NO_TWIN_RANKING = 'no_twin_ranking'
    PASSIVE_ONLY = 'passive_only'
    SINGLE_ACTION = 'single_action'

    @property
    def allows_probe(self):
        return self not in (Variant.DIAGNOSIS_FREE, Variant.PASSIVE_ONLY, Variant.SINGLE_ACTION)


def select_candidate(candidates, *, variant, belief, diagnosis_free_prior, operation_counts, objective):
    """Select among independently admitted candidates in their frozen priority order."""
    if not isinstance(variant, Variant):
        raise ValueError('Expected a declared intervention variant')
    if variant is Variant.SINGLE_ACTION:
        candidates = tuple(item for item in candidates if operation_counts[item.candidate_id] == 1)
    if variant is Variant.NO_TWIN_RANKING:
        return next((item.candidate_id for item in candidates if item.admissible), None)
    probabilities = diagnosis_free_prior if variant is Variant.DIAGNOSIS_FREE else belief
    ranking = rank_candidates(candidates, probabilities, objective=objective)
    return ranking[0] if ranking else None
