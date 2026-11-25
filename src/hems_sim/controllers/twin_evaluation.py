"""Evaluate matched candidate plans under explicitly selected Twin hypotheses."""

from dataclasses import dataclass, replace

from hems_sim.twins.rollout import HypotheticalPlan, RolloutResult, rollout
from .intervention import CandidateLoss, rank_candidates


@dataclass(frozen=True)
class TwinCandidate:
    candidate_id: str
    plan: HypotheticalPlan
    requires_thermal: bool = False
    requires_battery: bool = False


@dataclass(frozen=True)
class CandidateEvaluation:
    candidate_id: str
    supported: bool
    results: tuple[tuple[str, RolloutResult], ...]


def evaluate_candidates(frame, candidates, hypotheses, reference, operational, *, preference_version):
    """Branch from the same public frame with only the Operational version changed."""
    if (not candidates or not hypotheses
            or len({item.candidate_id for item in candidates}) != len(candidates)
            or len({label for label, _ in hypotheses}) != len(hypotheses)):
        raise ValueError('Expected distinct candidates and hypothesis labels')
    if any(item.plan.preference_version != preference_version for item in candidates):
        raise ValueError('Candidate uses a stale preference version')

    frames = tuple((label, replace(frame, operational=operational.snapshot(
        frame.decision_step, frame.reference.evidence, version_id=version))) for label, version in hypotheses)
    decisions = []
    for candidate in candidates:
        results = tuple((label, rollout(snapshot, candidate.plan, reference, operational))
                        for label, snapshot in frames)
        supported = all((not candidate.requires_thermal or row.thermal.status == 'predicted')
                        and (not candidate.requires_battery or row.battery.status == 'predicted')
                        for _, result in results for row in result.operational)
        decisions.append(CandidateEvaluation(candidate.candidate_id, supported, results))
    return tuple(decisions)


def rank_supported(evaluations, probabilities, score, *, objective):
    """Rank supported rollouts using an explicit outcome scorer.

    A scorer returns an Outcome or None when constraints or required
    outcomes cannot be verified under that hypothesis.
    """
    scored = []
    for evaluation in evaluations:
        labels = tuple(label for label, _ in evaluation.results)
        if set(labels) != probabilities.keys():
            raise ValueError('Every candidate must share the hypothesis set')
        by_label = dict(evaluation.results)
        outcomes = tuple(score(by_label[label]) for label in probabilities) if evaluation.supported else ()
        admitted = bool(outcomes) and all(outcome is not None for outcome in outcomes)
        scored.append(CandidateLoss(evaluation.candidate_id, outcomes if admitted else (), admitted))
    return rank_candidates(scored, tuple(probabilities.values()), objective=objective)
