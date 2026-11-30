"""Synthetic gate checks; these fixtures do not calibrate a real Jev model."""

from copy import deepcopy
import importlib.util
import json
import unittest

from hems_sim.paths import ROOT
from hems_sim.simulation.benchmark_sampling import split_roster

spec = importlib.util.spec_from_file_location('jev_calibration', ROOT / 'scripts/simulation/calibrate_jev_gates.py')
calibration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibration)


class JevCalibrationTests(unittest.TestCase):
    def setUp(self):
        manifest = json.loads(calibration.SPLIT_PATH.read_text())
        self.roster = split_roster(manifest)
        self.options = dict(model='fixture-v1', max_error=0, min_accepted=2,
                            transitions=manifest['transitions'])
        self.rows = []
        for split in ('fit', 'calibration'):
            assignment = next(row for row in self.roster.values() if row['split'] == split)
            for point in calibration.POINTS:
                for index, case in enumerate(sorted(calibration.CASES)):
                    identity = f'{split}:{point}:{case}'
                    self.rows.append(dict(split=split, point=point, case=case,
                                          episode_id=assignment['id'], decision_row=assignment['start'] + index,
                                          trace_id=identity, label_id=identity, model='fixture-v1',
                                          candidates=['hold', 'act'], accepted_choices=['hold'],
                                          choice='act' if case == 'ambiguous' else 'hold',
                                          confidence=.2 if case == 'ambiguous' else .9))

    def test_fit_selection_and_independent_calibration(self):
        gates = calibration.freeze(self.rows, self.roster, **self.options)
        for gate in gates.values():
            self.assertEqual(gate['minimum_confidence'], .9)
            self.assertEqual(gate['calibration']['accepted'], 2)
            self.assertEqual(gate['by_case']['calibration']['ambiguous']['accepted'], 0)
        rows = deepcopy(self.rows)
        rows[-1]['accepted_choices'] = ['act']
        with self.assertRaisesRegex(ValueError, 'independent calibration'):
            calibration.freeze(rows, self.roster, **self.options)

    def test_provenance_and_physical_split_isolation(self):
        for field in ('trace_id', 'label_id'):
            rows = deepcopy(self.rows)
            rows[9][field] = rows[0][field]
            with self.assertRaisesRegex(ValueError, 'provenance reused'):
                calibration.freeze(rows, self.roster, **self.options)
        roster = deepcopy(self.roster)
        fit = next(row for row in roster.values() if row['split'] == 'fit')
        other = next(row for row in roster.values() if row['split'] == 'calibration')
        other['physical_group'] = fit['physical_group']
        with self.assertRaisesRegex(ValueError, 'Cross-split'):
            calibration.freeze(self.rows, roster, **self.options)

    def test_invalid_support_and_held_out_rows(self):
        for overrides in ({'min_accepted': True}, {'min_accepted': 1.5}, {'transitions': 0}):
            with self.assertRaises(ValueError):
                calibration.freeze(self.rows, self.roster, **(self.options | overrides))
        rows = deepcopy(self.rows)
        rows[0]['split'] = 'test'
        with self.assertRaises(ValueError):
            calibration.freeze(rows, self.roster, **self.options)
