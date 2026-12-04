"""Hand-checked tests for the reference-paper diagnosers (2026-12-04)."""
from math import log
import unittest

import numpy as np

from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.diagnosis.reference_baselines import (CHANNELS, AgenticFDD, DiagnosticBN, EECL, NoisyOrBN, afdd_rules,
                                                    cosine_magnitude, eigen_entropy, probability_of_necessity,
                                                    select_evidence)
from hems_sim.twins.home import HomeAction, HomeHypothesis

HYPOTHESES = (HomeHypothesis(), HomeHypothesis('heating-half', ('heating_capacity',), heating_scale=.5),
              HomeHypothesis('ev-half', ('ev_power',), ev_power_scale=.5),
              HomeHypothesis('heat-and-ev', ('heating_capacity', 'ev_power'), heating_scale=.5, ev_power_scale=.5))
SIGMA = dict.fromkeys(CHANNELS, .1)
EXPECTED = dict(temperature_c=22., heating_kwh=2., cooling_kwh=0., ev_grid_kwh=3., battery_terminal_kwh=0.,
                battery_kwh=5.)


class NoisyOrTest(unittest.TestCase):
    def test_single_link_posterior_by_hand(self):
        bn = NoisyOrBN(('f',), {'f': .02}, {('f', 's'): .9})
        joint = bn.joint({'s': True})  # leak 0: only the fault explains the symptom
        self.assertAlmostEqual(bn.marginals(joint)['f'], 1.)
        joint = bn.joint({'s': False})
        # P(f | not s) = .02*.1 / (.02*.1 + .98)
        self.assertAlmostEqual(bn.marginals(joint)['f'], .002 / (.002 + .98))

    def test_noisy_or_combines_parents(self):
        bn = NoisyOrBN(('a', 'b'), {'a': .5, 'b': .5}, {('a', 's'): .9, ('b', 's'): .3})
        joint = bn.joint({'s': True})
        # weights: (0,0) 0; (0,1) .25*.3; (1,0) .25*.9; (1,1) .25*(1-.1*.7)
        expected_a = (.9 + .93) / (.3 + .9 + .93)
        self.assertAlmostEqual(bn.marginals(joint)['a'], expected_a)


class DbnTest(unittest.TestCase):
    def engine(self):
        return DiagnosticBN(dict(sigma=SIGMA, threshold_multiple=1., cpt_case='weighted'), HYPOTHESES)

    def test_healthy_hour(self):
        result = self.engine().update(dict(EXPECTED), dict(EXPECTED))
        self.assertEqual((result['status'], result['causes']), ('hypothesis', []))

    def test_heating_symptoms_isolate_heating(self):
        observed = dict(EXPECTED, temperature_c=21., heating_kwh=1.)
        result = self.engine().update(observed, dict(EXPECTED))
        self.assertEqual((result['status'], result['causes']), ('hypothesis', ['heating_capacity']))
        self.assertEqual(result['probabilities'].index(max(result['probabilities'])), 1)

    def test_temperature_only_points_to_sensor_or_unknown(self):
        result = self.engine().update(dict(EXPECTED, temperature_c=23.), dict(EXPECTED))
        self.assertNotEqual(result['causes'], ['heating_capacity'])


class EeclTest(unittest.TestCase):
    def test_eigen_entropy_bounds(self):
        aligned = cosine_magnitude(np.array([[1., 2., 3.], [2., 4., 6.]]))
        self.assertAlmostEqual(eigen_entropy(aligned), 0., places=9)
        orthogonal = cosine_magnitude(np.array([[1., 0.], [0., 1.]]))
        self.assertAlmostEqual(eigen_entropy(orthogonal), log(2))

    def test_probability_of_necessity(self):
        # all fault days synchronous, no baseline day synchronous: PN = 1
        self.assertAlmostEqual(probability_of_necessity(10, 0, 0, 10), 1.)
        # synchronicity equally likely without the fault: PN = 0
        self.assertAlmostEqual(probability_of_necessity(5, 5, 5, 5), 0.)

    def test_selection_keeps_synchronous_nodes(self):
        rng = np.random.default_rng(0)
        t = np.arange(16.)
        base = rng.normal(0, 1, (16, len(CHANNELS)))
        fault = base.copy()
        fault[:, 0] += 5 * t  # temperature and heating residuals drift together under the fault
        fault[:, 1] += 3 * t
        ranked = {'heating_capacity': ['temperature_c', 'heating_kwh', 'ev_grid_kwh']}
        structure, trace = select_evidence(ranked, {'heating_capacity': [(fault, base)] * 3}, .05)
        self.assertEqual(structure['heating_capacity'][:2], ['temperature_c', 'heating_kwh'])
        self.assertGreaterEqual(trace['heating_capacity'][-1]['pn'], .5)

    def test_learned_structure_diagnoses(self):
        policy = dict(sigma=SIGMA, threshold_multiple=1., cpt_case='uniform',
                      structure={'heating_capacity': ['heating_kwh'], 'ev_power': ['ev_grid_kwh']})
        result = EECL(policy, HYPOTHESES).update(dict(EXPECTED, ev_grid_kwh=1.5), dict(EXPECTED))
        self.assertEqual(result['causes'], ['ev_power'])


class AgenticFddTest(unittest.TestCase):
    contract = HomeContract(comfort_low_c=22.5, comfort_high_c=23.5, ev_deadlines=(31,))

    def rules(self, observed, action, virtual):
        return afdd_rules(contract=self.contract, action=action, observed=observed, expected=dict(EXPECTED),
                          virtual_temperature_c=virtual, thresholds={c: .3 for c in CHANNELS})

    def test_sensor_first(self):
        findings = self.rules(dict(EXPECTED, temperature_c=21.), HomeAction(.5, 0., 0.), virtual=22.4)
        self.assertEqual([f['fault_class'] for f in findings], ['A_sensor'])

    def test_actuator_then_load_then_setpoint(self):
        heating = self.rules(dict(EXPECTED, temperature_c=21., heating_kwh=1.), HomeAction(.5, 0., 0.), 21.)
        self.assertEqual(heating[0]['cause'], 'heating_capacity')
        load = self.rules(dict(EXPECTED, temperature_c=21.), HomeAction(1., 0., 0.), 21.)
        self.assertEqual(load[0]['fault_class'], 'C_load')
        setpoint = self.rules(dict(EXPECTED, temperature_c=21.), HomeAction(.2, 0., 0.), 21.)
        self.assertEqual(setpoint[0]['fault_class'], 'E_setpoint')

    def test_other_loops_and_disposition(self):
        engine = AgenticFDD(dict(sigma=dict.fromkeys(CHANNELS, .1), threshold_multiple=3.), HYPOTHESES)
        result = engine.update(dict(EXPECTED, temperature_c=23., ev_grid_kwh=1.), dict(EXPECTED),
                               contract=self.contract, action=HomeAction(0., 0., 1.), virtual_temperature_c=23.)
        self.assertEqual((result['status'], result['causes']), ('hypothesis', ['ev_power']))
        self.assertEqual(result['probabilities'][2], 1.)


if __name__ == '__main__':
    unittest.main()
