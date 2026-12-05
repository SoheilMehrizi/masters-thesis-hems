"""Online policies must abstain on ambiguity and preserve split isolation."""
from copy import deepcopy
from dataclasses import replace
import unittest

from hems_sim.diagnosis.home_calibration import CHANNELS, fit_scales
from hems_sim.diagnosis.home_online import select_policy, disposition, validate_policy
from hems_sim.experiments.home_runtime import _development_window
from hems_sim.diagnosis.home import HomeDiagnosis, HYPOTHESES
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomePrediction


def record(split, group, label):
    zero = dict.fromkeys(CHANNELS, 0.)
    predictions = {'nominal': zero, 'fault': dict(zero, heating_kwh=1.)}
    observed = predictions[label] if label != 'unknown' else dict(zero, heating_kwh=10.)
    return dict(split=split, physical_group=group, label=label, samples=[dict(
        source_step=20, available_at=21, observed=observed, predictions=predictions)])


class OnlineHomeTests(unittest.TestCase):
    def setUp(self):
        self.states = ('nominal', 'fault')
        self.parameters = fit_scales([record('fit', 'winter', state) for state in self.states], self.states)
        self.rows = [record('calibration', group, state) for group in ('spring', 'spring2')
                     for state in (*self.states, 'unknown')]
        selected = select_policy(self.rows, self.states, self.parameters)
        self.policy = dict(schema='home-online-response-v1', status='calibration_pass', states=self.states,
                           parameters=self.parameters, threshold=selected['selected_threshold'], margin=.1,
                           supported_labels=selected['supported_labels'], held_out_used=False)

    def test_no_support_from_repeats_or_development(self):
        self.assertEqual(select_policy(self.rows[:3] * 10, self.states, self.parameters)['status'],
                         'insufficient_online_support')
        with self.assertRaises(ValueError):
            select_policy([record('development', 'summer', 'nominal')], self.states, self.parameters)
        with self.assertRaises(ValueError):
            select_policy([record('calibration', 'winter', 'nominal')], self.states, self.parameters)

    def test_ambiguous_response_and_private_label_invariance(self):
        row = record('development', 'summer', 'fault')
        first = disposition(row, self.policy)
        row['label'] = 'nominal'
        second = disposition(row, self.policy)
        self.assertEqual(first['posterior'], second['posterior'])
        self.assertEqual(first['status'], 'hypothesis')
        row['samples'][0]['predictions']['nominal'] = deepcopy(row['samples'][0]['observed'])
        self.assertEqual(disposition(row, self.policy)['status'], 'abstain')
        self.assertEqual(disposition(record('development', 'summer', 'unknown'), self.policy)['status'], 'unknown')

    def test_invalid_or_unvalidated_policy_fails_closed(self):
        for update in (dict(status='failed'), dict(threshold=.01), dict(held_out_used=True),
                       dict(states=('fault', 'nominal')), dict(supported_labels=['secret'])):
            with self.assertRaises(ValueError):
                validate_policy(self.policy | update, self.states)
        invalid = deepcopy(self.policy)
        invalid['parameters']['scales']['temperature_c'] = float('nan')
        with self.assertRaises(ValueError):
            validate_policy(invalid, self.states)

    def test_online_disposition_does_not_inherit_nominal_prior_certainty(self):
        states = tuple(h.name for h in HYPOTHESES if h.name != 'thermal-offset')
        policy = self.policy | dict(states=states, supported_labels=list(states) + ['unknown'])
        opening = HomeObservation(20, 23., .5, .3, True, (('outdoor_dry_bulb_temperature', 10.),))
        meters = tuple((key, 0.) for key in ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh'))
        settled = replace(opening, step=21, meter_source_step=20, meters=meters)
        exact = HomePrediction(23., 5., 12., 0., 0., 0., 0., 0., True)
        predictions = [exact] + [replace(exact, heating_kwh=1.)] * (len(HYPOTHESES) - 1)
        model = HomeDiagnosis('opaque', 20, response_policy=policy)
        first = model.update(opening, settled, predictions, battery_capacity_kwh=10.)
        self.assertEqual(first['status'], 'hypothesis')
        following = replace(settled, step=22, meter_source_step=21)
        ambiguous = model.update(settled, following, [exact] * len(HYPOTHESES), battery_capacity_kwh=10.)
        self.assertEqual(ambiguous['status'], 'abstain')
        self.assertEqual(ambiguous['causes'], [])
        with self.assertRaises(ValueError):
            model.update(settled, following, [exact] * len(HYPOTHESES), battery_capacity_kwh=10.)

    def test_approved_expansion_excludes_held_out_and_unassigned_windows(self):
        for start in (984, 1104, 1656, 1776, 4344, 4512, 6312, 6432):  # stratified_split_v2 (approved 2026-11-30)
            self.assertTrue(_development_window('development', start, 32, 2022))
        from unittest import mock
        from hems_sim.paths import ROOT as _root
        with mock.patch('hems_sim.experiments.protocol_freeze.FREEZE_PATH', _root / 'no-freeze.json'):
            for split, start in (('test', 6744), ('test', 1224), ('development', 4345), ('fit', 4512),
                                 ('development', 4848)):
                with self.assertRaises(ValueError):
                    _development_window(split, start, 32, 2022)


if __name__ == '__main__':
    unittest.main()
