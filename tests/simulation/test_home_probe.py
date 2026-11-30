"""Probe utility preserves outcome units and the approved priority order."""
import unittest
from dataclasses import replace
import json

from hems_sim.diagnosis.bounded_home_probe import evaluate_test, admit_probe
from hems_sim.paths import ROOT
from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomeAction, HomePrediction


class HomeProbeTests(unittest.TestCase):
    def test_probe_policy_and_contract_are_enforced_before_dispatch(self):
        policy = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())['probe_policy']
        opening = HomeObservation(17, 23., .5, .3, True, ())
        prediction = HomePrediction(23., 5., 13., 1., 0., 0., 0., 1., True)
        nominal = {'stationary_battery': {'capacity': 10.}, 'ev_battery': {'capacity': 40.}}
        options = dict(policy=policy, used_probes=0, allowed_actions=frozenset({'ev'}),
                       ev_minimum_kwh=12., isolated_simulation=True)
        def check(action=HomeAction(ev=.08), predictions=(prediction,), **overrides):
            return admit_probe(opening, HomeAction(), action, predictions, HomeContract(), nominal,
                               **(options | overrides))
        self.assertEqual(check(), '')
        self.assertEqual(check(isolated_simulation=False), 'isolated_simulation_required')
        self.assertEqual(check(used_probes=3), 'probe_budget_exhausted')
        self.assertEqual(check(cancelled=True), 'cancelled')
        self.assertEqual(check(allowed_actions=frozenset()), 'authority_denied')
        self.assertEqual(check(HomeAction(ev=.2)), 'probe_magnitude_exceeded')
        self.assertEqual(check(HomeAction(ev=.08, battery=.01)), 'one_device_probe_required')
        self.assertEqual(check(predictions=()), 'missing_probe_prediction')
        self.assertEqual(check(predictions=(prediction, replace(prediction, temperature_c=25.))), 'predicted_comfort_violation')

    def test_informative_test_and_burden(self):
        # Two actions exchange a one-kWh deadline miss across two causes.
        outcomes = (((0., 0., 1.), (1., 0., 1.)), ((1., 0., 1.), (0., 0., 1.)))
        result = evaluate_test((.5, .5), ((1., 0.), (0., 1.)), outcomes, burden=(0., 0., .2))
        self.assertEqual(result.status, 'positive_value')
        self.assertEqual(result.passive, (.5, 0., 1.))
        self.assertEqual(result.after_test, (0., 0., 1.2))
        self.assertEqual(evaluate_test((.5, .5), ((1.,), (1.,)), outcomes,
                                       burden=(0., 0., .2)).status, 'prefer_passive')
        self.assertEqual(evaluate_test((.5, .5), ((1., 0.), (0., 1.)), outcomes,
                                       burden=(.6, 0., 0.)).status, 'prefer_passive')

    def test_unsupported_evidence_is_not_valued(self):
        with self.assertRaises(ValueError):
            evaluate_test((.5, .5), ((1.,), (.5, .5)), (((0., 0., 0.), (1., 0., 0.)),), burden=(0., 0., 0.))
