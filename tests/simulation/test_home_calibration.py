"""Calibration must preserve physical groups and reject missing/held-out evidence."""
from copy import deepcopy
import unittest

from hems_sim.diagnosis.home_calibration import CHANNELS, fit_scales, calibrate, score


def record(split, group, label):
    values = {channel: 0. for channel in CHANNELS}
    predictions = {'nominal': values, 'fault': dict(values, heating_kwh=1.)}
    observed = predictions[label] if label != 'unknown' else dict(values, heating_kwh=10.)
    return dict(split=split, physical_group=group, label=label, samples=[dict(
        source_step=20, available_at=21, observed=observed, predictions=predictions)])


class HomeCalibrationTests(unittest.TestCase):
    states = ('nominal', 'fault')

    def setUp(self):
        self.fit = [record('fit', 'winter', state) for state in self.states]
        self.parameters = fit_scales(self.fit, self.states)

    def test_fit_excludes_calibration_and_unknown_parameters(self):
        with self.assertRaises(ValueError):
            fit_scales([record('calibration', 'spring', 'nominal')], self.states)
        with self.assertRaises(ValueError):
            fit_scales(self.fit[:1], self.states)
        self.assertEqual(fit_scales(self.fit + [record('fit', 'winter', 'unknown')], self.states), self.parameters)

    def test_repeats_do_not_create_independent_support(self):
        rows = [record('calibration', 'spring', state) for state in (*self.states, 'unknown')] * 10
        result = calibrate(rows, self.states, self.parameters)
        self.assertEqual(result['status'], 'insufficient_calibration_support')
        self.assertEqual(result['grid'][0]['physical_groups'], 1)
        rows += [record('calibration', 'spring-2', state) for state in (*self.states, 'unknown')]
        self.assertEqual(calibrate(rows, self.states, self.parameters)['status'], 'candidate_pass')

    def test_missing_nonfinite_timestamps_and_test_are_rejected(self):
        original = record('calibration', 'spring', 'nominal')
        changes = []
        row = deepcopy(original)
        row['split'] = 'test'
        changes.append(row)
        row = deepcopy(original)
        row['samples'][0]['available_at'] = 20
        changes.append(row)
        row = deepcopy(original)
        row['samples'][0]['observed']['heating_kwh'] = float('nan')
        changes.append(row)
        row = deepcopy(original)
        del row['samples'][0]['predictions']['fault']
        changes.append(row)
        for row in changes:
            with self.assertRaises(ValueError):
                score([row], self.states, self.parameters, .59)

    def test_development_cannot_tune_the_gate(self):
        with self.assertRaises(ValueError):
            calibrate([record('development', 'summer', 'nominal')], self.states, self.parameters)
        with self.assertRaisesRegex(ValueError, 'overlap'):
            calibrate([record('calibration', 'winter', 'nominal')], self.states, self.parameters)
