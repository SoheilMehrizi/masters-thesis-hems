"""Adaptive-model baseline: converges to the true scale on an excited device, keeps
unexcited parameters, and plans with a single full-confidence point model."""
import unittest
from types import SimpleNamespace

from hems_sim.diagnosis.adaptive import AdaptiveModel
from hems_sim.twins.home import HomeAction


class StubTwin:
    """Temperature rises by 2 C per unit heating command times the heating scale."""

    def predict(self, opening, action, hypothesis, *, pv_kwh, load_kwh, thermal_value=None):
        temperature = thermal_value if thermal_value is not None else \
            opening.temperature_c + 2. * max(action.hvac, 0.) * hypothesis.heating_scale
        return SimpleNamespace(temperature_c=temperature, battery_kwh=5., ev_kwh=10., supported=True)


def state(temperature):
    return SimpleNamespace(temperature_c=temperature, battery_soc=.5, ev_soc=.25, ev_connected=False)


class AdaptiveModelTest(unittest.TestCase):
    def test_converges_on_excited_device_only(self):
        model, twin = AdaptiveModel(), StubTwin()
        for _ in range(4):
            opening = state(20.)
            settled = state(20. + 2. * .6 * .5)  # true heating scale 0.6 at command 0.5
            model.update(twin, opening, HomeAction(.5, 0., 0.), settled, pv_kwh=0., load_kwh=0.,
                         battery_capacity_kwh=10., ev_capacity_kwh=40.)
        self.assertAlmostEqual(model.estimates['heating_scale'], .6, places=6)
        self.assertEqual(model.estimates['cooling_scale'], 1.)
        self.assertEqual(model.updates['cooling_scale'], 0)
        hypothesis = model.hypothesis()
        self.assertEqual((hypothesis.name, hypothesis.causes), ('adaptive', ()))
        self.assertEqual(model.snapshot()['status'], 'adaptive_estimate')

    def test_no_update_without_excitation(self):
        model = AdaptiveModel()
        model.update(StubTwin(), state(20.), HomeAction(0., 0., 0.), state(19.), pv_kwh=0., load_kwh=0.,
                     battery_capacity_kwh=10., ev_capacity_kwh=40.)
        self.assertEqual(model.estimates, {k: 1. for k in model.estimates})
