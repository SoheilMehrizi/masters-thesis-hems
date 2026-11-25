"""Matched categorical rule and Bayesian development baselines."""

from dataclasses import dataclass
from math import fsum, log

from .joint_filter import EvidenceStamp, Likelihood


@dataclass(frozen=True)
class Signature:
    channel: str
    value: str
    evidence: EvidenceStamp


def rule_weights(signatures, rule, state_ids):
    """Return no decision for absent, ambiguous, or contradictory rule triggers."""
    assignments = {rule[(item.channel, item.value)] for item in signatures
                   if (item.channel, item.value) in rule}
    if len(assignments) != 1:
        return None
    target, = assignments
    if target not in state_ids:
        raise ValueError('Rule references an undeclared state')
    return tuple(int(state_id == target) for state_id in state_ids)


def categorical_likelihood(belief, signatures, tables, *, version):
    """Use a state-to-observable Bayesian star with explicit categorical tables.

    Each table maps a channel to one normalized outcome distribution per
    joint state. Callers must select independent channels or encode a
    correlated group as a single categorical channel.
    """
    if not signatures:
        return None
    if len({item.channel for item in signatures}) != len(signatures):
        raise ValueError('Use at most one signature per categorical channel')
    scores = [0.0] * len(belief.log_probabilities)
    for item in signatures:
        distributions = tables.get(item.channel)
        if distributions is None:
            return None
        if len(distributions) != len(scores):
            raise ValueError('Expected a conditional distribution for each state')
        for i, distribution in enumerate(distributions):
            if (not all(0 < value <= 1 for value in distribution.values())
                    or abs(fsum(distribution.values()) - 1) > 1e-12):
                raise ValueError('Expected smoothed categorical conditional probabilities')
            if item.value not in distribution:
                return None
            scores[i] += log(distribution[item.value])
    return Likelihood(belief.space_id, belief.step, version, tuple(item.evidence for item in signatures),
                      log_weights=tuple(scores))
