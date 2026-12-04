"""Validity features added 2026-11-30: tariff look-ahead, sensor model, oracle witness,
probe selection, EV contract variation and the approved stratified split."""
from dataclasses import replace
import unittest

import numpy as np

from hems_sim.controllers.home_planning import battery_shadow_price, price_aware_allocation
from hems_sim.experiments.home_runtime import oracle_hypothesis, run_home
from hems_sim.simulation.home_observations import HomeObservation, corrupt, validate_noise, without_response_meters


def observation(**overrides):
    base = dict(step=21, temperature_c=23., battery_soc=.5, ev_soc=.4, ev_connected=True,
                thermal_features=(('outdoor_dry_bulb_temperature', 30.),),
                meters=(('heating_kwh', 0.), ('cooling_kwh', 1.), ('ev_grid_kwh', 2.), ('battery_terminal_kwh', .5),
                        ('settled_temperature_c', 23.)), meter_source_step=20)
    return HomeObservation(**dict(base, **overrides))


class TariffLookaheadTest(unittest.TestCase):
    def test_cheapest_hours_allocation(self):
        # 10 kWh needed, 4 kWh/h, prices: now peak, then two off-peak hours, then peak.
        self.assertEqual(price_aware_allocation(10., 4., [.35, .18, .18, .35]), [2., 4., 4., 0.])
        self.assertEqual(price_aware_allocation(4., 4., [.18, .18]), [4., 0.])  # earlier first on ties
        self.assertEqual(price_aware_allocation(12., 4., [.35, .18]), [8., 4.])  # shortfall forced now
        self.assertEqual(price_aware_allocation(0., 4., [.35]), [0.])

    def test_battery_shadow_price_uses_published_peak(self):
        nominal = {'stationary_battery': {'power_efficiency_curve': [[0., .9], [1., .9]]}}
        self.assertAlmostEqual(battery_shadow_price(nominal, [.18, .35, .18]), .315)
        self.assertEqual(battery_shadow_price(nominal, []), 0.)


class SensorModelTest(unittest.TestCase):
    def test_noise_is_seeded_and_bounded(self):
        noise = validate_noise(dict(temperature_c=.3, meter_kwh=.1, soc=.5))
        a = corrupt(observation(), np.random.default_rng(1), noise)
        b = corrupt(observation(), np.random.default_rng(1), noise)
        self.assertEqual(a, b)
        self.assertNotEqual(a.temperature_c, 23.)
        self.assertTrue(0 <= a.battery_soc <= 1 and 0 <= a.ev_soc <= 1)
        self.assertEqual(a.step, 21)
        disconnected = corrupt(observation(ev_connected=False, ev_soc=-.1), np.random.default_rng(1), noise)
        self.assertEqual(disconnected.ev_soc, -.1)  # disconnected sentinel untouched
        clean = observation()
        self.assertIs(corrupt(clean, np.random.default_rng(1), None), clean)

    def test_invalid_noise_and_missing_meters(self):
        for bad in (dict(temperature_c=-1.), dict(other=1.), dict(missing_response_probability=2.)):
            with self.assertRaises(ValueError):
                validate_noise(bad)
        stripped = without_response_meters(observation())
        self.assertEqual(dict(stripped.meters), {'settled_temperature_c': 23.})


class WitnessAndOptionsTest(unittest.TestCase):
    def test_oracle_uses_exact_recipe_after_onset_only(self):
        # Signature (scenario, local hour, onset) since 2026-12-04 (time-varying truth).
        self.assertEqual(oracle_hypothesis('heating_capacity_065', 16, 16).heating_scale, .65)
        self.assertEqual(oracle_hypothesis('heating_capacity_065', 15, 16).heating_scale, 1.)
        both = oracle_hypothesis('cooling_and_battery', 20, 16)
        self.assertEqual((both.cooling_scale, both.battery_efficiency_scale), (.5, .8))
        self.assertEqual(oracle_hypothesis('pv_output', 20, 16).causes, ())  # not representable in the Twin

    def test_invalid_conditions_rejected_before_simulation(self):
        for options in (dict(ev_profile='random'), dict(observation_noise=dict(soc=-1.)),
                        dict(twin_mismatch=dict(hvac_power=0.)), dict(twin_mismatch=dict(pv=1.1))):
            with self.assertRaises(ValueError):
                run_home(**options)


class ProbeSelectionTest(unittest.TestCase):
    def test_probe_requires_decision_value_and_admission(self):
        from hems_sim.controllers.home_contracts import HomeContract
        from hems_sim.diagnosis.bounded_home_probe import select_probe
        from hems_sim.twins.home import HomeAction, HomeHypothesis, HomePrediction
        policy = dict(status='authorized_simulation_only', duration_intervals=1, maximum_probes_per_episode=3,
                      maximum_devices_per_probe=1,
                      maximum_normalized_command_change=dict(hvac=.01, battery=.1, ev=.08))
        hyps = [HomeHypothesis('ok'), HomeHypothesis('weak', battery_efficiency_scale=.8)]
        nominal = {'stationary_battery': {'capacity': 10.}, 'ev_battery': {'capacity': 40.}}
        scales = {'battery_terminal_kwh': .01}

        def predict(action, hypothesis):
            # Battery response separates the hypotheses only when the battery moves.
            flow = action.battery * (1. if hypothesis.name == 'ok' else .8)
            return HomePrediction(23., 5., 0., 1., 0., 0., flow, 0., True)

        opening = observation(ev_connected=False, ev_soc=-.1)
        contract = HomeContract(ev_deadlines=(31,))
        # Next decision is better under 'weak' only if we know it is weak: value exists.
        outcomes = [[(0., 0., 1.), (0., 0., 3.)], [(0., 0., 2.), (0., 0., 2.)]]
        common = dict(opening=opening, belief=(.5, .5), hypotheses=hyps, decision_outcomes=outcomes, predict=predict,
                      contract=contract, nominal=nominal, policy=policy, allowed_actions={'battery'},
                      ev_minimum_kwh=0., scales=scales, price=.18)
        probe, record = select_probe(baseline=HomeAction(), used_probes=0, **common)
        self.assertIsNotNone(probe)
        self.assertEqual(record['device'], 'battery')
        self.assertAlmostEqual(abs(probe.battery), .1)
        # Already excited by the baseline command: nothing extra to learn.
        probe, record = select_probe(baseline=HomeAction(battery=.5), used_probes=0, **common)
        self.assertIsNone(probe)
        probe, record = select_probe(baseline=HomeAction(), used_probes=3, **common)
        self.assertEqual(record['reason'], 'probe_budget_exhausted')


if __name__ == '__main__':
    unittest.main()
