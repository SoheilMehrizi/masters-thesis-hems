"""D5 payload contract v2 (approved 2026-12-01 after the live pilot): the model sees the
objective, noise-free Twin scores and no duplicate commands; the choice it is offered
still starts with the Twin's top-ranked candidate."""
import json
import unittest

from hems_sim.controllers.model_protocol import ModelReply
from hems_sim.experiments.home_runtime import public_value


class PublicValueTest(unittest.TestCase):
    def test_noise_removed_and_rounded(self):
        self.assertEqual(public_value({'a': 8e-26, 'b': [1.23456789, -3e-12], 'c': 'x', 'd': 2}),
                         {'a': 0., 'b': [1.2346, 0.], 'c': 'x', 'd': 2})


class CapturingProvider:
    def __init__(self):
        self.requests = []

    def __call__(self, system_prompt, body):
        request = json.loads(body)
        self.requests.append(request)
        if request['point'] == 'D1':
            choice = 'replan'
        else:
            choice = json.loads(request['snapshot']['context_json'])['twin_ranking'][0]
        return ModelReply(json.dumps({'request_id': request['request_id'], 'choice': choice}), 'capture')


class PayloadEpisodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hems_sim.experiments.home_runtime import run_home
        cls.provider = CapturingProvider()
        cls.episode = run_home(split='development', start=4344, transitions=32, seed=2022, scenario='ev_power',
                           method='full', tariff='tou', model_provider=cls.provider)

    def contexts(self):
        return [json.loads(r['snapshot']['context_json']) for r in self.provider.requests if r['point'] == 'D5']

    def test_objective_scores_and_merged_duplicates(self):
        contexts = self.contexts()
        self.assertTrue(contexts)
        for context in contexts:
            self.assertIn('lexicographically', context['objective'])
            self.assertEqual(set(context['candidate_scores']), set(context['twin_ranking']))
            commands = [json.dumps(c['action'], sort_keys=True) for c in context['candidate_outcomes']]
            self.assertEqual(len(commands), len(set(commands)))
            self.assertEqual([c['candidate_id'] for c in context['candidate_outcomes']], context['twin_ranking'])
            for scores in context['candidate_scores'].values():
                for value in scores.values():
                    self.assertTrue(value == 0 or abs(value) >= 1e-9)

    def test_top_ranked_candidate_is_offered_and_chosen(self):
        for decision in self.episode['decisions']:
            if decision.get('offered'):
                self.assertEqual(decision['offered'][0], decision['candidate_rank'][0])
                self.assertEqual(decision['selection'], decision['candidate_rank'][0])

    def test_safe(self):
        self.assertEqual(self.episode['metrics']['physical_violation_intervals'], 0)
        self.assertEqual(self.episode['metrics']['authority_violation_intervals'], 0)
