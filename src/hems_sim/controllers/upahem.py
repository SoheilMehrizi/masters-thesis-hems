"""Typed reward/state adaptation loop inspired by Du et al., Algorithm 1."""

import json
from dataclasses import asdict, dataclass
from math import exp, isfinite

from .direct_llm import unique_fields
from .rule_based import OUTDOOR, TEMPERATURE


METHOD_ID = 'la-upahem-adapted-v1'
FEATURES = ('outside_gap', 'comfort_error')


@dataclass(frozen=True)
class Candidate:
    cost_weight: float
    comfort_weight: float
    feature: str

    def __post_init__(self):
        weights = (self.cost_weight, self.comfort_weight)
        if (not all(type(w) in (int, float) and isfinite(w) and 0 <= w <= 1 for w in weights)
                or abs(sum(weights) - 1) > 1e-8 or self.feature not in FEATURES):
            raise ValueError('Invalid reward weights or state feature')

    def reward(self, cost, violation):
        return self.cost_weight * exp(-cost) + self.comfort_weight * exp(-violation)

    def state_feature(self, public, band):
        indoor = public[TEMPERATURE]
        if self.feature == 'outside_gap':
            return public[OUTDOOR] - indoor
        return (band[0] + band[1]) / 2 - indoor


def adapt(provider, train_and_score, preference, *, rounds=2, candidate_count=2, initial_policy=None):
    """Generate and score candidates, then warm start from the selected actor."""
    if rounds < 1 or candidate_count < 2:
        raise ValueError('Expected at least one round and two candidates')

    def invoke(role, instruction, **context):
        prompt = f'Role: {role}. {instruction} Return only the specified JSON object.'
        reply = provider(prompt, json.dumps(dict(preference=preference, **context), allow_nan=False))
        if not isinstance(reply.content, str) or len(reply.content) > 8192:
            raise ValueError('Invalid adaptation reply size')
        value = json.loads(reply.content, object_pairs_hook=unique_fields)
        if not isinstance(value, dict):
            raise ValueError('Expected a JSON object from the adaptation model')
        return value

    def select(evidence):
        eligible = {key: item for key, item in evidence.items() if item['metrics']['meets_calibration_band']}
        choices = eligible or evidence
        reply = invoke('search', 'Return exactly {"selected": "<candidate ID>"}. Choose from the supplied '
                       'candidates based on comfort violations first and electricity cost second.',
                       candidates=choices)
        if set(reply) != {'selected'} or not isinstance(reply['selected'], str) or reply['selected'] not in choices:
            raise ValueError('Search reply selected an unknown candidate')
        return reply['selected']

    memory, evidence, artifacts = [], {}, {}
    warm_start = initial_policy
    for iteration in range(rounds):
        reply = invoke('generation', 'Return exactly {"candidates": [...]}. Each entry has cost_weight, '
                       'comfort_weight (nonnegative, sum to 1), and one allowed feature. Generate distinct '
                       'candidates. The confirmed comfort band must stay unchanged.',
                       count=candidate_count, features=FEATURES, recent_rounds=memory[-1:])
        if set(reply) != {'candidates'} or not isinstance(reply['candidates'], list):
            raise ValueError('Invalid candidate response')
        try:
            candidates = [Candidate(**item) for item in reply['candidates']]
        except TypeError as error:
            raise ValueError('Unexpected candidate parameters') from error
        if len(candidates) != candidate_count or len(set(candidates)) != candidate_count:
            raise ValueError('Expected the requested number of distinct candidates')

        current = {}
        for index, candidate in enumerate(candidates):
            candidate_id = f'{iteration + 1}.{index + 1}'
            metrics, artifacts[candidate_id] = train_and_score(candidate, warm_start)
            current[candidate_id] = dict(candidate=asdict(candidate), metrics=metrics)
        evidence.update(current)
        analysis = invoke('analysis', 'Return exactly {"feedback": "<brief improvement suggestion>"}. '
                          'Use the reported validation outcomes and preserve the confirmed band.',
                          candidates=current)
        if (set(analysis) != {'feedback'} or not isinstance(analysis['feedback'], str)
                or not 1 <= len(analysis['feedback']) <= 1000):
            raise ValueError('Invalid round feedback')
        selected = select(current)
        memory.append(dict(candidates=current, feedback=analysis['feedback'], selected=selected))
        warm_start = artifacts[selected]

    selected = select(evidence)
    return selected, artifacts[selected], memory
