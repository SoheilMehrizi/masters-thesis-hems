"""Exact forward filtering over explicit finite joint diagnostic states."""

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from math import exp, fsum, isclose, isfinite, log


def digest(record):
    body = json.dumps(asdict(record), sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(body.encode()).hexdigest()


def _number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _probabilities(values):
    return (bool(values) and all(_number(value) and 0 <= value <= 1 for value in values)
            and isclose(fsum(values), 1.0, rel_tol=0, abs_tol=1e-12))


def _log_sum(values):
    largest = max(values)
    return largest + log(fsum(exp(value - largest) for value in values))


def _normalize(log_mass):
    valid = [value for value in log_mass if value is not None]
    if not valid:
        return None
    largest = max(valid)
    total = log(fsum(exp(value - largest) for value in valid))
    return tuple(None if value is None else (value - largest) - total for value in log_mass)


@dataclass(frozen=True)
class JointState:
    state_id: str
    causes: tuple[str, ...] = ()
    unmodeled: bool = False

    def __post_init__(self):
        if (not self.state_id or not isinstance(self.causes, tuple) or type(self.unmodeled) is not bool
                or not all(isinstance(cause, str) and cause for cause in self.causes)
                or len(set(self.causes)) != len(self.causes)):
            raise ValueError('Invalid joint diagnostic state')


@dataclass(frozen=True)
class StateSpace:
    graph_id: str
    states: tuple[JointState, ...]

    def __post_init__(self):
        if (not self.graph_id or not isinstance(self.states, tuple) or not self.states
                or not all(isinstance(state, JointState) for state in self.states)
                or len({state.state_id for state in self.states}) != len(self.states)):
            raise ValueError('Expected a graph and distinct joint state IDs')

    @property
    def space_id(self):
        return digest(self)


@dataclass(frozen=True)
class Belief:
    space_id: str
    step: int
    log_probabilities: tuple[float | None, ...]
    assimilated_ids: tuple[str, ...] = ()
    conditioned: bool = False
    last_kernel_id: str | None = None
    last_likelihood_id: str | None = None

    @property
    def probabilities(self):
        return tuple(0.0 if value is None else exp(value) for value in self.log_probabilities)


@dataclass(frozen=True)
class TransitionKernel:
    space_id: str
    source_step: int
    context_id: str
    rows: tuple[tuple[tuple[int, float], ...], ...]  # destination index, probability

    @property
    def kernel_id(self):
        return digest(self)


@dataclass(frozen=True)
class EvidenceStamp:
    evidence_id: str
    available_at: int


@dataclass(frozen=True)
class Likelihood:
    space_id: str
    decision_step: int
    likelihood_version: str
    evidence: tuple[EvidenceStamp, ...]
    weights: tuple[float, ...] = ()  # Joint likelihood or density in catalog order.
    log_weights: tuple[float | None, ...] | None = None  # None entries mark structural zeros.

    @property
    def likelihood_id(self):
        return digest(self)


@dataclass(frozen=True)
class Update:
    status: str
    likelihood_id: str
    posterior: Belief | None


class JointFilter:
    def __init__(self, space):
        self.space = space

    def initialize(self, step, prior):
        if type(step) is not int or step < 0 or len(prior) != len(self.space.states) or not _probabilities(prior):
            raise ValueError('Expected a normalized initial joint distribution')
        masses = tuple(log(value) if value else None for value in prior)
        return Belief(self.space.space_id, step, _normalize(masses))

    def _check(self, belief):
        if (belief.space_id != self.space.space_id or type(belief.step) is not int or belief.step < 0
                or len(belief.log_probabilities) != len(self.space.states)
                or not all(value is None or _number(value) and value <= 0 for value in belief.log_probabilities)
                or not _probabilities(belief.probabilities)):
            raise ValueError('Belief is invalid for this state space')

    def advance(self, belief, kernel):
        """Apply a one-step context-dependent joint transition."""
        self._check(belief)
        count = len(self.space.states)
        if (kernel.space_id != belief.space_id or type(kernel.source_step) is not int
                or kernel.source_step != belief.step or not kernel.context_id or len(kernel.rows) != count):
            raise ValueError('Kernel does not match the belief boundary or state space')
        incoming = [[] for _ in self.space.states]
        for row, mass in zip(kernel.rows, belief.log_probabilities, strict=True):
            destinations = [index for index, _ in row]
            if (len(set(destinations)) != len(destinations)
                    or not all(type(index) is int and 0 <= index < count for index in destinations)
                    or not _probabilities([weight for _, weight in row])):
                raise ValueError('Invalid sparse transition row')
            if mass is not None:
                for destination, weight in row:
                    if weight:
                        incoming[destination].append(mass + log(weight))
        combined = tuple(_log_sum(values) if values else None for values in incoming)
        return replace(belief, step=belief.step + 1, log_probabilities=_normalize(combined), conditioned=False,
                       last_kernel_id=kernel.kernel_id)

    def condition(self, belief, likelihood):
        """Consume one joint likelihood bundle for the current decision."""
        self._check(belief)
        ids = tuple(stamp.evidence_id for stamp in likelihood.evidence)
        if (likelihood.space_id != belief.space_id or type(likelihood.decision_step) is not int
                or likelihood.decision_step != belief.step or not likelihood.likelihood_version):
            raise ValueError('Likelihood does not match the belief boundary or state space')
        if likelihood.log_weights is None:
            if (len(likelihood.weights) != len(self.space.states)
                    or not all(_number(value) and value >= 0 for value in likelihood.weights)):
                raise ValueError('Expected nonnegative likelihood weights in state order')
            scores = tuple(log(value) if value else None for value in likelihood.weights)
        else:
            scores = likelihood.log_weights
            if (likelihood.weights or len(scores) != len(self.space.states)
                    or not all(value is None or _number(value) for value in scores)):
                raise ValueError('Specify only one set of finite log weights or explicit zeros in state order')
        if (belief.conditioned or not ids or len(set(ids)) != len(ids)
                or set(ids) & set(belief.assimilated_ids)
                or any(not stamp.evidence_id or type(stamp.available_at) is not int
                       or not 0 <= stamp.available_at <= belief.step for stamp in likelihood.evidence)):
            raise ValueError('Duplicate, future, or already assimilated evidence')
        supported = tuple((mass, score) for mass, score in zip(belief.log_probabilities, scores, strict=True))
        largest = max((score for mass, score in supported if mass is not None and score is not None), default=None)
        if largest is None:
            return Update('inconsistent_evidence', likelihood.likelihood_id, None)
        combined = tuple(mass + (score - largest) if mass is not None and score is not None else None
                         for mass, score in supported)
        if not all(value is None or isfinite(value) for value in combined):
            raise ValueError('Log likelihood span exceeds representable belief range')
        normalized = _normalize(combined)
        posterior = replace(belief, log_probabilities=normalized,
                            assimilated_ids=belief.assimilated_ids + ids, conditioned=True,
                            last_likelihood_id=likelihood.likelihood_id)
        return Update('conditioned', likelihood.likelihood_id, posterior)

    def probability(self, belief, *, all_causes=(), unmodeled=None):
        """Sum one joint event, with an optional unmodeled-cause filter."""
        self._check(belief)
        requested = set(all_causes)
        declared = {cause for state in self.space.states for cause in state.causes}
        if not requested <= declared or unmodeled is not None and type(unmodeled) is not bool:
            raise ValueError('Unknown cause or invalid unmodeled filter')
        return fsum(mass for state, mass in zip(self.space.states, belief.probabilities, strict=True)
                    if requested <= set(state.causes) and (unmodeled is None or unmodeled == state.unmodeled))
