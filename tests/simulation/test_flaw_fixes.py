"""Regression tests for the 2026-11-30 analysis fixes (opt-in, defaults unchanged)."""
from types import SimpleNamespace
import unittest

from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.controllers.home_planning import HomeCandidate, rank_home_candidates
from hems_sim.experiments.home_runtime import DEFAULT_ONSET_STEP, _development_window, run_home
from hems_sim.twins.home import HomeAction, HomeHypothesis, HomePrediction


def prediction(temperature_c):
    return HomePrediction(temperature_c, 5., 0., 0., 0., 0., 0., 0., True)


class TableTwin:
    """Returns a fixed predicted temperature per (candidate action, hypothesis)."""

    def __init__(self, table):
        self.table = table

    def predict(self, opening, action, hypothesis, *, pv_kwh, load_kwh):
        return prediction(self.table[action.hvac, hypothesis.name])


class RobustRankingTest(unittest.TestCase):
    def setUp(self):
        self.hypotheses = (HomeHypothesis('likely'), HomeHypothesis('rare', heating_scale=.5))
        # Candidate A is ideal under the likely cause but leaves the band by 2 C
        # under the rare one; B is always 0.3 C outside the band.
        self.twin = TableTwin({(.1, 'likely'): 23., (.1, 'rare'): 25.5,
                               (.2, 'likely'): 23.8, (.2, 'rare'): 23.8})
        self.candidates = (HomeCandidate('A', HomeAction(hvac=.1), None, 0.),
                           HomeCandidate('B', HomeAction(hvac=.2), None, 0.))
        self.kwargs = dict(pv_kwh=0., load_kwh=0., price=.18, ev_minimum_kwh=0.)
        self.opening = SimpleNamespace(ev_connected=False)
        self.contract = HomeContract(ev_deadlines=(31,))

    def rank(self, robust):
        return rank_home_candidates(self.twin, self.opening, self.candidates, self.contract, self.hypotheses,
                                    (.9, .1), robust=robust, **self.kwargs)[0]

    def test_expected_ranking_is_default_behaviour(self):
        self.assertEqual(rank_home_candidates(self.twin, self.opening, self.candidates, self.contract,
                                              self.hypotheses, (.9, .1), **self.kwargs)[0], ('A', 'B'))
        self.assertEqual(self.rank(False), ('A', 'B'))

    def test_robust_ranking_uses_worst_case(self):
        self.assertEqual(self.rank(True), ('B', 'A'))

    def test_robust_flag_must_be_boolean(self):
        with self.assertRaises(ValueError):
            self.rank('yes')


class RunConfigurationTest(unittest.TestCase):
    def test_default_onset_is_unchanged(self):
        self.assertEqual(DEFAULT_ONSET_STEP, 16)

    def test_invalid_onset_and_policy_rejected_before_simulation(self):
        for onset in (14, 32, '16', 16.0):
            with self.assertRaises(ValueError):
                run_home(transitions=32, onset_step=onset)
        with self.assertRaises(ValueError):
            run_home(uncertainty_policy='optimistic')

    def test_expansion_windows_pass_row_access_check(self):
        import json
        from hems_sim.paths import ROOT
        approved = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
        for split in ('fit', 'calibration', 'development'):
            for start in approved['physical_group_starts'][split]:
                self.assertTrue(_development_window(split, start, 32, 2022))
        from unittest import mock
        with mock.patch('hems_sim.experiments.protocol_freeze.FREEZE_PATH', ROOT / 'no-freeze.json'):
            for start in approved['physical_group_starts']['test']:  # locked without a freeze
                with self.assertRaises(ValueError):
                    _development_window('test', start, 32, 2022)
        with self.assertRaises(ValueError):  # dropped from the approved split
            _development_window('development', 4680, 32, 2022)


if __name__ == '__main__':
    unittest.main()
