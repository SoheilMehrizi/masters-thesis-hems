"""Hand-calculated fixtures for the 2026-12-03 metrics."""
import unittest

from hems_sim.evaluation.diagnostic_metrics import (expected_calibration_error, gate_interventions, inference_cost,
                                                    time_to_supported_diagnosis)


class TimeToDiagnosisTest(unittest.TestCase):
    decisions = [dict(local=15, status='hypothesis', causes=['heating_capacity']),   # before onset: ignored
                 dict(local=16, status='abstain', causes=[]),
                 dict(local=17, status='hypothesis', causes=['ev_power']),            # wrong cause
                 dict(local=18, status='hypothesis', causes=['heating_capacity'])]

    def test_first_correct_emission_counts_from_onset(self):
        self.assertEqual(time_to_supported_diagnosis(self.decisions, ('heating_capacity',), 16), 3)

    def test_cause_sets_compare_unordered_and_exactly(self):
        both = [dict(local=16, status='hypothesis', causes=['heating_capacity', 'ev_power'])]
        self.assertEqual(time_to_supported_diagnosis(both, ('ev_power', 'heating_capacity'), 16), 1)
        self.assertIsNone(time_to_supported_diagnosis(both, ('ev_power',), 16))

    def test_empty_truth_rejected(self):
        with self.assertRaises(ValueError):
            time_to_supported_diagnosis(self.decisions, (), 16)


class CalibrationTest(unittest.TestCase):
    def test_perfect_and_overconfident(self):
        self.assertAlmostEqual(expected_calibration_error([.25, .25, .25, .25], [1, 0, 0, 0], bins=4), 0.)
        # Two bins: (0.9 conf, 0 correct) and (0.1 conf, 0 correct): ECE = .5*.9 + .5*.1 = .5
        self.assertAlmostEqual(expected_calibration_error([.9, .1], [0, 0], bins=10), .5)

    def test_confidence_one_lands_in_last_bin(self):
        self.assertAlmostEqual(expected_calibration_error([1.], [1], bins=10), 0.)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            expected_calibration_error([1.2], [1])
        with self.assertRaises(ValueError):
            expected_calibration_error([], [])


class GateAndCostTest(unittest.TestCase):
    def test_scenario_faults_and_warmup_excluded(self):
        decisions = [dict(local=10, fallback='no_admissible_finite_candidate'),
                     dict(local=14, fallback='no_delivery'),
                     dict(local=15, fallback='no_admissible_finite_candidate'),
                     dict(local=16, fallback='predicted_comfort_violation'),
                     dict(local=17, fallback=None)]
        self.assertEqual(gate_interventions(decisions),
                         {'no_admissible_finite_candidate': 1, 'predicted_comfort_violation': 1})

    def test_inference_cost(self):
        events = [dict(input_tokens=100, output_tokens=10, elapsed_seconds=2.),
                  dict(input_tokens=None, output_tokens=None, elapsed_seconds=1.5)]
        self.assertEqual(inference_cost(events), dict(calls=2, input_tokens=100, output_tokens=10,
                                                      model_seconds=3.5, events_missing_usage=1))
