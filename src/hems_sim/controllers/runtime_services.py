"""Shared SCM and Twin boundary for a public, decision-bound snapshot."""

from dataclasses import dataclass

from hems_sim.diagnosis.disposition import diagnose
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.residuals import capture_predictions, digest
from hems_sim.twins.synchronization import TwinFrame

from .twin_evaluation import evaluate_candidates


@dataclass(frozen=True)
class RuntimeServices:
    frame: TwinFrame
    reference: ReferenceTwin
    operational: OperationalTwin
    preference_version: int

    @property
    def evidence_id(self):
        return digest(self.frame)

    def predictions(self, forecast_version):
        return capture_predictions(self.frame, self.reference, self.operational, forecast_version=forecast_version)

    def diagnosis(self, inference, state, policy, evidence=None):
        if (state.episode_id, state.belief.step) != (self.frame.episode_id, self.frame.decision_step):
            raise ValueError('Diagnostic belief does not match the public snapshot')
        return diagnose(inference, inference.condition(state, evidence), policy)

    def rollout(self, candidates, hypotheses):
        return evaluate_candidates(self.frame, candidates, hypotheses, self.reference, self.operational,
                                   preference_version=self.preference_version)
