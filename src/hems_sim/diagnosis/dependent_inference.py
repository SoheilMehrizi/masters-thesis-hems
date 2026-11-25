"""Run dependent diagnostic beliefs at successive public decision cutoffs."""

from dataclasses import dataclass, replace
from types import MappingProxyType

from hems_sim.simulation.benchmark_records import PUBLIC_OBSERVATIONS
from hems_sim.twins.residuals import ResidualEvidence
from hems_sim.twins.synchronization import Observation

from .joint_filter import Belief, EvidenceStamp, JointFilter, Likelihood, StateSpace, TransitionKernel, digest


@dataclass(frozen=True)
class ContextModel:
    context_id: str
    transition_rows: tuple[tuple[tuple[int, float], ...], ...]
    likelihood_versions: tuple[str, ...] = ()

    def __post_init__(self):
        if (not isinstance(self.transition_rows, tuple)
                or any(not isinstance(row, tuple) or any(not isinstance(entry, tuple) for entry in row)
                       for row in self.transition_rows)
                or not isinstance(self.likelihood_versions, tuple)):
            raise ValueError('Context transitions and likelihood versions must be immutable tuples')


@dataclass(frozen=True)
class JointParameters:
    version: str
    space: StateSpace
    prior: tuple[float, ...]
    contexts: tuple[ContextModel, ...]

    def __post_init__(self):
        if not isinstance(self.prior, tuple) or not isinstance(self.contexts, tuple):
            raise ValueError('Prior and context models must be immutable tuples')

    @property
    def parameter_id(self):
        return digest(self)


@dataclass(frozen=True)
class EvidenceItem:
    episode_id: str
    stamp: EvidenceStamp
    source_ids: tuple[str, ...]
    observation_step: int | None = None

    @classmethod
    def from_residual(cls, residual: ResidualEvidence):
        if (residual.status != 'computed' or residual.observation is None
                or residual.observed_minus_predicted is None
                or residual.observation.available_at > residual.evaluated_step):
            raise ValueError('Expected a computed residual with an available public observation')
        source = observation_source_id(residual.observation)
        return cls(residual.episode_id, EvidenceStamp(residual.evidence_id, residual.evaluated_step),
                   (source,), residual.observation.source_step)


def observation_source_id(observation: Observation) -> str:
    """Identify one public reading across projections with different arrival times."""
    if (observation.source != 'controller_view' or observation.channel not in PUBLIC_OBSERVATIONS
            or type(observation.source_step) is not int or type(observation.available_at) is not int
            or not 0 <= observation.source_step <= observation.available_at):
        raise ValueError('Expected an eligible public observation')
    return f'observation:{observation.channel}:{observation.source_step}'


@dataclass(frozen=True)
class JointEvidence:
    episode_id: str
    parameter_id: str
    context_id: str
    decision_step: int
    version: str
    items: tuple[EvidenceItem, ...]
    weights: tuple[float, ...] = ()
    log_weights: tuple[float | None, ...] | None = None


@dataclass(frozen=True)
class InferenceState:
    episode_id: str
    episode_start: int
    parameter_id: str
    context_id: str
    belief: Belief
    assimilated_sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class InferenceResult:
    status: str
    state: InferenceState
    evaluated_block_id: str | None = None


class DependentInference:
    def __init__(self, parameters: JointParameters):
        self.parameters = parameters
        self.filter = JointFilter(parameters.space)
        self.parameter_id = parameters.parameter_id
        contexts = {context.context_id: context for context in parameters.contexts}
        if (not parameters.version or not contexts or not all(contexts)
                or len(contexts) != len(parameters.contexts)
                or any(not all(context.likelihood_versions) for context in parameters.contexts)):
            raise ValueError('Expected a versioned parameter set with distinct public contexts')
        self._contexts = MappingProxyType(contexts)
        initial = self.filter.initialize(0, parameters.prior)
        for context in parameters.contexts:
            self.filter.advance(initial, self._kernel(context, 0))

    def _context(self, context_id):
        if context_id not in self._contexts:
            raise ValueError('No model for the supplied public context')
        return self._contexts[context_id]

    def _kernel(self, context, source_step):
        return TransitionKernel(self.parameters.space.space_id, source_step, context.context_id,
                                context.transition_rows)

    def _check(self, state):
        if state.parameter_id != self.parameter_id:
            raise ValueError('Inference state belongs to a different parameter set')
        return self._context(state.context_id)

    def initialize(self, *, episode_id: str, start_step: int, context_id: str) -> InferenceState:
        if not episode_id:
            raise ValueError('Expected a public episode ID')
        self._context(context_id)
        return InferenceState(episode_id, start_step, self.parameter_id, context_id,
                              self.filter.initialize(start_step, self.parameters.prior))

    def advance(self, state: InferenceState, *, next_context_id: str) -> InferenceState:
        """Predict using the source context, then bind the next cutoff's context."""
        source = self._check(state)
        self._context(next_context_id)
        predicted = self.filter.advance(state.belief, self._kernel(source, state.belief.step))
        return replace(state, context_id=next_context_id, belief=predicted)

    def condition(self, state: InferenceState, block: JointEvidence | None = None) -> InferenceResult:
        """Assimilate one joint block from a trusted public evidence builder."""
        context = self._check(state)
        if block is None:
            return InferenceResult('conditioned' if state.belief.conditioned else 'prior_only', state)
        if (block.episode_id != state.episode_id or block.parameter_id != state.parameter_id
                or block.context_id != state.context_id or type(block.decision_step) is not int
                or block.decision_step != state.belief.step or not block.version):
            raise ValueError('Evidence block belongs to a different episode, model, context, or cutoff')
        if (state.belief.conditioned or not block.items
                or any(item.episode_id != state.episode_id or not item.source_ids or not item.stamp.evidence_id
                       or type(item.stamp.available_at) is not int
                       or not state.episode_start <= item.stamp.available_at <= block.decision_step
                       or (item.observation_step is not None
                           and (type(item.observation_step) is not int
                                or not state.episode_start <= item.observation_step <= item.stamp.available_at))
                       for item in block.items)):
            raise ValueError('Evidence must be unassimilated and available within the episode cutoff')
        stamps = tuple(item.stamp for item in block.items)
        evidence_ids = {stamp.evidence_id for stamp in stamps}
        if len(evidence_ids) != len(stamps) or evidence_ids.intersection(state.belief.assimilated_ids):
            raise ValueError('Duplicate or already assimilated evidence')
        # A jointly scored block can share parent readings internally. Each
        # parent reading may affect only one successfully assimilated block.
        sources = dict.fromkeys(source for item in block.items for source in item.source_ids)
        if not all(sources) or sources.keys() & set(state.assimilated_sources):
            raise ValueError('Missing or already assimilated evidence sources')
        if block.version not in context.likelihood_versions:
            return InferenceResult('evidence_unsupported', state, digest(block))
        likelihood = Likelihood(state.belief.space_id, state.belief.step, block.version, stamps,
                                block.weights, block.log_weights)
        update = self.filter.condition(state.belief, likelihood)
        if update.posterior is None:
            return InferenceResult(update.status, state, digest(block))
        updated = replace(state, belief=update.posterior, assimilated_sources=state.assimilated_sources + tuple(sources))
        return InferenceResult(update.status, updated, digest(block))

    def probabilities(self, state: InferenceState):
        """Return the full joint distribution, cause marginals, and unmodeled mass."""
        self._check(state)
        states = self.parameters.space.states
        causes = sorted({cause for regime in states for cause in regime.causes})
        return {
            'states': {regime.state_id: mass for regime, mass in zip(states, state.belief.probabilities, strict=True)},
            'causes': {cause: self.probability(state, all_causes=(cause,)) for cause in causes},
            'unmodeled': self.probability(state, unmodeled=True),
        }

    def probability(self, state: InferenceState, *, all_causes=(), unmodeled=None):
        self._check(state)
        return self.filter.probability(state.belief, all_causes=all_causes, unmodeled=unmodeled)
