"""Tests for the 2026-11-30 researcher decisions: Bayes baseline, TOU tariff,
off-catalogue scenarios, robust variant and posterior-support generation."""
import unittest

from hems_sim.diagnosis.bayes_baseline import fit_gaussian_scales, posterior, prior, validate_policy
from hems_sim.diagnosis.home_calibration import CHANNELS
from hems_sim.experiments.home_runtime import (FLAT_PRICE, METHODS, RECIPES, declared_price, posterior_support,
                                               run_home)

STATES = ('nominal', 'fault')


def record(label, observed_heating, split='fit', group='fit:240'):
    zero = dict.fromkeys(CHANNELS, 0.)
    return dict(split=split, physical_group=group, label=label, samples=[dict(
        source_step=20, available_at=21, observed=dict(zero, heating_kwh=observed_heating),
        predictions={'nominal': zero, 'fault': dict(zero, heating_kwh=1.)})])


class BayesBaselineTest(unittest.TestCase):
    def setUp(self):
        rows = [record('nominal', .1), record('nominal', -.1), record('fault', 1.1, group='fit:408'),
                record('fault', .9, group='fit:408')]
        self.policy = fit_gaussian_scales(rows, STATES)

    def test_rms_scales_fit_on_fit_split_only(self):
        self.assertAlmostEqual(self.policy['scales']['heating_kwh'], .1)
        self.assertEqual(self.policy['scales']['temperature_c'], 1e-4)
        validate_policy(self.policy, STATES)
        with self.assertRaises(ValueError):
            fit_gaussian_scales([record('nominal', 0., split='calibration')], STATES)

    def test_static_posterior_identifies_and_abstains(self):
        zero = dict.fromkeys(CHANNELS, 0.)
        predictions = {'nominal': zero, 'fault': dict(zero, heating_kwh=1.)}
        probabilities, status, winner = posterior(dict(zero, heating_kwh=1.), predictions, self.policy)
        self.assertEqual((status, STATES[winner]), ('hypothesis', 'fault'))
        # Halfway evidence: the prior favours nominal but not decisively enough
        # only if the likelihood is flat; with sigma=0.1 it is decisive, so use
        # a wider policy to check abstention.
        wide = dict(self.policy, scales=dict.fromkeys(CHANNELS, 10.))
        _, status, _ = posterior(dict(zero, heating_kwh=.5), predictions, wide)
        self.assertEqual(status, 'hypothesis')  # prior .9 nominal dominates flat evidence
        tied = dict(wide, minimum_probability=.95)
        self.assertEqual(posterior(dict(zero, heating_kwh=.5), predictions, tied)[1], 'abstain')

    def test_prior_matches_scm_nominal_mass(self):
        self.assertEqual(prior(STATES), (.9, .1))


class RuntimeDecisionTest(unittest.TestCase):
    def test_tariff_lookup_uses_published_schedule(self):
        self.assertEqual(declared_price('flat', 18), FLAT_PRICE)
        self.assertEqual(declared_price('tou', 16), .35)
        self.assertEqual(declared_price('tou', 20), .35)
        self.assertEqual(declared_price('tou', 21), .18)
        with self.assertRaises(ValueError):
            declared_price('tou', 0)

    def test_off_catalogue_scenarios_and_robust_variant_registered(self):
        for name, factor in (('heating_capacity_065', .65), ('cooling_capacity_035', .35),
                             ('battery_discharge_040', .4), ('battery_efficiency_090', .9)):
            self.assertEqual(RECIPES[name][0][1], factor)
        self.assertIn('full_robust', METHODS)
        self.assertEqual(RECIPES['unmodeled_ev_power'], (('ev_power', .7),))

    def test_posterior_support_set(self):
        self.assertEqual(posterior_support((.7, .2, .05, .05), mass=.9, maximum=3), [0, 1])
        self.assertEqual(posterior_support((.4, .3, .2, .1), mass=.9, maximum=2), [0, 1])
        self.assertEqual(posterior_support((1., 0., 0.), mass=.9, maximum=3), [0])

    def test_invalid_options_rejected_before_simulation(self):
        for options in (dict(tariff='dynamic'), dict(candidate_generation='all')):
            with self.assertRaises(ValueError):
                run_home(**options)


if __name__ == '__main__':
    unittest.main()


class RankingAndReplyRegressionTest(unittest.TestCase):
    """Regressions found on 2026-11-30: noise-driven ranking and fenced live replies."""

    def test_negligible_expected_risk_does_not_outrank_cost(self):
        from types import SimpleNamespace
        from hems_sim.controllers.home_contracts import HomeContract
        from hems_sim.controllers.home_planning import HomeCandidate, rank_home_candidates
        from hems_sim.twins.home import HomeAction, HomeHypothesis, HomePrediction

        class Twin:  # 'cheap' leaves 1e-36-scale EV risk only under an unlikely hypothesis
            def predict(self, opening, action, hypothesis, *, pv_kwh, load_kwh):
                ev = 10. - (1. if action.ev == .2 and hypothesis.name == 'rare' else 0.)
                grid = 1. if action.ev == .2 else 5.
                return HomePrediction(23., 5., ev, grid, 0., 0., 0., 0., True)

        candidates = (HomeCandidate('expensive', HomeAction(ev=1.), None, 0.),
                      HomeCandidate('cheap', HomeAction(ev=.2), None, 0.))
        hypotheses = (HomeHypothesis('likely'), HomeHypothesis('rare', ev_power_scale=.5))
        options = dict(pv_kwh=0., load_kwh=0., price=.18, ev_minimum_kwh=10.)
        opening = SimpleNamespace(ev_connected=True)
        rank, _ = rank_home_candidates(Twin(), opening, candidates, HomeContract(ev_deadlines=(31,)), hypotheses,
                                       (1 - 1e-36, 1e-36), **options)
        self.assertEqual(rank[0], 'cheap')
        rank, _ = rank_home_candidates(Twin(), opening, candidates, HomeContract(ev_deadlines=(31,)), hypotheses,
                                       (.5, .5), **options)
        self.assertEqual(rank[0], 'expensive')  # a real risk still dominates cost
        rank, _ = rank_home_candidates(Twin(), opening, candidates, HomeContract(ev_deadlines=(31,)), hypotheses,
                                       (.5, .5), tolerances=(0., 1., 0.), **options)
        self.assertEqual(rank[0], 'cheap')  # unless it is inside the declared tolerance
        with self.assertRaises(ValueError):
            rank_home_candidates(Twin(), opening, candidates, HomeContract(ev_deadlines=(31,)), hypotheses,
                                 (.5, .5), tolerances=(0., -1., 0.), **options)

    def test_single_markdown_fence_is_accepted(self):
        import json as _json
        from hems_sim.controllers.agent_workflow import CandidateSet, Snapshot, Topology, coordinate
        from hems_sim.controllers.direct_llm import ModelReply
        snapshot = Snapshot(1, 1, (('hour', 1),), ('eligible',))
        candidates = CandidateSet(('replan',), (), ('a', 'b'))

        def fenced(_prompt, request):
            body = _json.loads(request)
            choice = 'replan' if body['point'] == 'D1' else 'b'
            return ModelReply('```json\n' + _json.dumps({'request_id': body['request_id'], 'choice': choice}) + '\n```',
                              'fixture')

        result = coordinate(Topology.HIERARCHICAL, snapshot, candidates,
                            {role: fenced for role in ('coordinator', 'diagnosis', 'intervention')}, call_budget=5)
        self.assertEqual(result.proposal_id, 'b')

        def prose(_prompt, request):
            return ModelReply('Sure! ```json {"choice": "b"} ```', 'fixture')

        result = coordinate(Topology.HIERARCHICAL, snapshot, candidates, {'coordinator': prose}, call_budget=5)
        self.assertEqual(result.reason, 'invalid_output')
