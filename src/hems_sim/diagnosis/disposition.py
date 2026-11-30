"""Convert eligible joint beliefs into planner-facing diagnostic decisions."""

from dataclasses import dataclass
from math import fsum, isclose


@dataclass(frozen=True)
class DecisionPolicy:
    version: str
    parameter_id: str
    supported_contexts: frozenset[str]
    minimum_probability: float
    minimum_margin: float

    def __post_init__(self):
        if (not self.version or not self.parameter_id or not 0.5 <= self.minimum_probability <= 1
                or not 0 <= self.minimum_margin <= 1):
            raise ValueError('Invalid diagnostic decision policy')


@dataclass(frozen=True)
class Diagnosis:
    status: str
    reason: str
    episode_id: str
    step: int
    policy_version: str
    evidence_id: str | None
    causes: tuple[str, ...] = ()
    probability: float | None = None


@dataclass(frozen=True)
class CalibrationRow:
    group_id: str
    expected: str
    predicted: str
    confidence: float
    correct: bool


def select_probability_floor(rows, thresholds, *, maximum_risk, minimum_groups):
    """Maximize grouped coverage within an explicitly supplied risk budget."""
    rows, thresholds = tuple(rows), tuple(thresholds)
    if (not 0 <= maximum_risk <= 1 or type(minimum_groups) is not int or minimum_groups < 1
            or not thresholds or not all(.5 <= threshold <= 1 for threshold in thresholds)
            or any(not isinstance(row.group_id, str) or not row.group_id.strip()
                   or type(row.confidence) not in (int, float) or not 0 <= row.confidence <= 1
                   or row.expected not in ('healthy', 'diagnosed', 'unknown')
                   or row.predicted not in ('healthy', 'diagnosed', 'unknown', 'abstain')
                   or type(row.correct) is not bool
                   or row.correct != (row.predicted == row.expected) for row in rows)):
        raise ValueError('Invalid development selection bounds or rows')
    groups = {}
    for row in rows:
        groups.setdefault(row.group_id, []).append(row)
    required = {'healthy', 'diagnosed', 'unknown'}
    if any(len({row.group_id for row in rows if row.expected == label}) < minimum_groups
           for label in required):
        return None
    eligible = []
    for threshold in thresholds:
        total, failures = 0.0, 0.0
        selected_groups = {label: set() for label in required}
        for members in groups.values():
            selected = [row for row in members if row.predicted != 'abstain' and row.confidence >= threshold]
            total += len(selected) / len(members)
            failures += sum(not row.correct for row in selected) / len(members)
            for row in selected:
                if row.correct and row.expected in required:
                    selected_groups[row.expected].add(row.group_id)
        if (total and failures / total <= maximum_risk
                and all(len(group_ids) >= minimum_groups for group_ids in selected_groups.values())):
            eligible.append((total / len(groups), threshold))
    return max(eligible)[1] if eligible else None


def diagnose(inference, result, policy: DecisionPolicy) -> Diagnosis:
    """Rank complete cause assignments, aggregating equivalent regimes."""
    state = result.state
    readout = inference.probabilities(state)

    def decision(status, reason, causes=(), mass=None):
        return Diagnosis(status, reason, state.episode_id, state.belief.step,
                         policy.version, result.evaluated_block_id, causes, mass)

    if result.status != 'conditioned' or not state.belief.conditioned or result.evaluated_block_id is None:
        reason = {
            'prior_only': 'missing_evidence', 'evidence_unsupported': 'unsupported_evidence',
            'inconsistent_evidence': 'inconsistent_evidence',
        }.get(result.status, 'missing_assimilation_provenance')
        return decision('abstain', reason)
    if state.parameter_id != policy.parameter_id or state.context_id not in policy.supported_contexts:
        return decision('abstain', 'uncalibrated_context')

    groups = {}
    for regime in inference.parameters.space.states:
        key = None if regime.unmodeled else tuple(sorted(regime.causes))
        groups.setdefault(key, []).append(readout['states'][regime.state_id])
    ranked = sorted(((key, fsum(masses)) for key, masses in groups.items()), key=lambda item: -item[1])
    causes, mass = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    if isclose(mass, runner_up, abs_tol=1e-12) or mass - runner_up < policy.minimum_margin:
        return decision('abstain', 'ambiguous_assignment', mass=mass)
    if mass < policy.minimum_probability:
        return decision('abstain', 'insufficient_support', mass=mass)
    if causes is None:
        return decision('unknown', 'supported_unmodeled_mass', mass=mass)
    return decision('diagnosed' if causes else 'healthy', 'supported_assignment', causes, mass)
