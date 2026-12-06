"""Noise-aware comfort handler: planning band from one-step prediction errors (2026-12-06)."""
import unittest

from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.experiments.home_runtime import planning_contract, validate_comfort_handler


class ComfortHandlerTests(unittest.TestCase):
    def setUp(self):
        self.contract = HomeContract(ev_deadlines=(31,))
        self.handler = validate_comfort_handler({})

    def test_disabled_is_identity(self):
        plan, record = planning_contract(self.contract, [.5, .5, .5], None)
        self.assertIs(plan, self.contract)
        self.assertIsNone(record)

    def test_needs_minimum_samples(self):
        plan, record = planning_contract(self.contract, [.2, -.2], self.handler)
        self.assertIs(plan, self.contract)
        self.assertEqual(record['margin_c'], 0.)

    def test_margin_and_bias(self):
        # Plant runs 0.1 C warmer than predicted, spread 0.1 C: aim 0.1 C lower and 0.1 C inside.
        plan, record = planning_contract(self.contract, [0., .2, 0., .2], self.handler)
        self.assertAlmostEqual(record['bias_c'], .1)
        self.assertAlmostEqual(record['margin_c'], .1)
        self.assertAlmostEqual(plan.comfort_low_c, 22.5 - .1 + .1)
        self.assertAlmostEqual(plan.comfort_high_c, 23.5 - .1 - .1)

    def test_caps_keep_a_usable_band(self):
        handler = validate_comfort_handler(dict(k=5.))
        plan, record = planning_contract(self.contract, [-2., 2., -2., 2.], handler)
        self.assertLessEqual(record['margin_c'], .3)
        self.assertGreaterEqual(plan.comfort_high_c - plan.comfort_low_c, .1 - 1e-9)

    def test_rejects_invalid_settings(self):
        for bad in (dict(k=-1.), dict(window=1), dict(margin_cap_c=1.), dict(unknown=1), dict(bias=1)):
            with self.assertRaises(ValueError):
                validate_comfort_handler(bad)


if __name__ == '__main__':
    unittest.main()
