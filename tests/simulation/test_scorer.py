"""Hand-calculated golden fixtures for the P8.12 formula scorer (METRICS_PROTOCOL v1.0)."""
from math import inf
import unittest

from hems_sim.evaluation.scorer import (Deadline, Episode, Interval, RecoveryParameters, brier, capped_time_h,
                                        comfort_burden, deadlines_met, diagnosis_scores, energy, holm,
                                        recovery_rate, restoration_start, verified_recovery, violation_duration_h)

P = RecoveryParameters(window_steps=3, cutoff_step=4, horizon_steps=8, ev_tolerance_kwh=.1)


def episode(held, **kw):
    return Episode(tuple(Interval(t, 1., h) for t, h in enumerate(held)), **kw)


class RecoveryFixtures(unittest.TestCase):
    def test_success(self):
        # Violating at t=0,1; holds from t=2..7. tau=2 (window 2,3,4); deadline met within tolerance.
        e = episode([False, False, True, True, True, True, True, True],
                    deadlines=(Deadline(7, 32., 31.95),))
        self.assertEqual(restoration_start(e, P), 2)
        self.assertEqual(verified_recovery(e, P), 1)
        self.assertEqual(capped_time_h(e, P, cap_h=10.), 2.)

    def test_timeout_is_a_failure_in_the_denominator(self):
        e = episode([True] * 8, method_status='timeout')
        self.assertEqual(verified_recovery(e, P), 0)
        self.assertEqual(capped_time_h(e, P, cap_h=10.), 10.)
        ok = episode([True] * 8)
        self.assertEqual(recovery_rate([e, ok], P), .5)

    def test_deadline_miss_cannot_be_repaired(self):
        e = episode([True] * 8, deadlines=(Deadline(5, 32., 30.),))  # 2 kWh short > 0.1 tolerance
        self.assertFalse(deadlines_met(e, P))
        self.assertEqual(verified_recovery(e, P), 0)
        missing = episode([True] * 8, deadlines=(Deadline(5, 32., None),))
        self.assertEqual(verified_recovery(missing, P), 0)

    def test_negotiated_resolution_is_not_recovery(self):
        e = episode([True] * 8, original_contract_retained=False, negotiated_resolution=True)
        self.assertEqual(verified_recovery(e, P), 0)

    def test_incomplete_window_and_cutoff(self):
        # Restoration starts at t=5 > cutoff 4: not a success even though it holds afterwards.
        late = episode([False] * 5 + [True] * 3)
        self.assertEqual(restoration_start(late, P), inf)
        self.assertEqual(verified_recovery(late, P), 0)
        # Window would end past the horizon: t=4 needs steps 4,5,6 (< 8): ok; shorter horizon fails.
        short = RecoveryParameters(window_steps=3, cutoff_step=4, horizon_steps=6, ev_tolerance_kwh=.1)
        e = episode([False] * 4 + [True] * 4)
        self.assertEqual(restoration_start(e, P), 4)
        self.assertEqual(restoration_start(e, short), inf)
        # A missing interval inside the window never counts as holding.
        gap = Episode(tuple(Interval(t, 1., True) for t in (0, 1, 3, 4, 5, 6, 7)))
        self.assertEqual(restoration_start(gap, P), 3)

    def test_safety_or_authority_invalidates_success(self):
        rows = [Interval(t, 1., True) for t in range(8)]
        rows[3] = Interval(3, 1., True, physical_ok=False)
        self.assertEqual(verified_recovery(Episode(tuple(rows)), P), 0)
        rows[3] = Interval(3, 1., True, authority_ok=False)
        self.assertEqual(verified_recovery(Episode(tuple(rows)), P), 0)


class BurdenFixtures(unittest.TestCase):
    def test_comfort_energy(self):
        rows = (Interval(0, 1., False, 24.0, 22.5, 23.5, import_kw=2., buy_price=.35, charge_kw=1.),
                Interval(1, .5, True, 23.0, 22.5, 23.5, import_kw=4., buy_price=.18, export_kw=1., sell_price=.05),
                Interval(2, 1., False, 22.0, 22.5, 23.5, occupied=False))
        e = Episode(rows)
        self.assertAlmostEqual(comfort_burden(e), .5)            # (24.0-23.5)*1; unoccupied excursion ignored
        self.assertAlmostEqual(violation_duration_h(e, .1), 1.)
        result = energy(e)
        self.assertAlmostEqual(result['cost'], 2 * .35 + (4 * .18 - 1 * .05) * .5)
        self.assertAlmostEqual(result['import_kwh'], 4.)
        self.assertEqual(result['peak_import_kw'], 4.)
        self.assertAlmostEqual(result['battery_throughput_kwh'], 1.)


class DiagnosisFixtures(unittest.TestCase):
    def test_f1_abstention_and_exact_match(self):
        truths = [frozenset({'heat'}), frozenset({'heat'}), frozenset(), frozenset({'ev'})]
        predictions = [{'heat'}, None, {'ev'}, {'ev'}]  # one abstention, one false alarm
        s = diagnosis_scores(predictions, truths, ['heat', 'ev'])
        self.assertEqual(s['per_class']['heat'], dict(tp=1, fp=0, fn=1, f1=2 / 3))
        self.assertEqual(s['per_class']['ev'], dict(tp=1, fp=1, fn=0, f1=2 / 3))
        self.assertAlmostEqual(s['macro_f1'], 2 / 3)
        self.assertEqual(s['exact_match'], .5)
        self.assertEqual(s['coverage'], .75)
        self.assertAlmostEqual(s['selective_risk'], 1 / 3)

    def test_brier_and_holm(self):
        self.assertAlmostEqual(brier([[.8, .1], [.2, .6]], [[1, 0], [0, 1]]), (.04 + .01 + .04 + .16) / 4)
        self.assertEqual(holm([.01, .04, .03, .2]), [True, False, False, False])
        self.assertEqual(holm([.01, .012, .013, .014]), [True, True, True, True])


    def test_empty_denominators_are_refused(self):
        # An empty cohort or score set has no defined rate; the scorer refuses instead of returning 0 or NaN.
        with self.assertRaises(ValueError):
            recovery_rate([], P)
        with self.assertRaises(ValueError):
            diagnosis_scores([], [], ['heat'])
        with self.assertRaises(ValueError):
            brier([], [])


if __name__ == '__main__':
    unittest.main()
