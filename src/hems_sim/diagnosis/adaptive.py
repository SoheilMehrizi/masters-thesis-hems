"""Adaptive-model baseline (researcher decision 2026-12-03): online re-estimation
of Twin device parameters, with no causal model, no hypothesis catalogue and no
abstention.

This is the classic adaptive-control answer to equipment degradation: keep a
continuous estimate of each device's parameter (heating / cooling capacity scale,
EV charger power scale, battery discharge scale and efficiency scale) and plan with
the re-fitted model. After every controlled hour, each parameter whose device was
actually exercised is re-fitted by forgetting-factor least squares over a fixed
grid: the dispatched command is re-predicted under every grid value (the other
parameters held at their current estimates) and compared with the measured
outcome. Unexcited devices keep their estimate (no information). Planning then uses
a single model, HomeHypothesis('adaptive', **estimates), with full confidence.

Contrast with the workflow: the SCM compares discrete causal explanations,
reports interventional equivalence classes and abstains; this baseline always
commits to a point estimate.
"""
from dataclasses import replace

import numpy as np

from ..twins.home import HomeAction, HomeHypothesis

PARAMETERS = {
    'heating_scale': np.round(np.arange(.2, 1.2001, .05), 4),
    'cooling_scale': np.round(np.arange(.2, 1.2001, .05), 4),
    'ev_power_scale': np.round(np.arange(.2, 1.2001, .05), 4),
    'battery_discharge_scale': np.round(np.arange(.1, 1.2001, .05), 4),
    'battery_efficiency_scale': np.round(np.arange(.6, 1.1001, .025), 4),
}
FORGETTING = .8          # weight of the previous accumulated error per hour
MIN_EXCITATION = 1e-3    # normalized command below which a device carries no information


class AdaptiveModel:
    def __init__(self):
        self.estimates = {name: 1. for name in PARAMETERS}
        self._cost = {name: np.zeros(len(grid)) for name, grid in PARAMETERS.items()}
        self.updates = {name: 0 for name in PARAMETERS}

    def hypothesis(self):
        return HomeHypothesis('adaptive', (), **self.estimates)

    def snapshot(self):
        return {'status': 'adaptive_estimate', 'parameters': dict(self.estimates), 'updates': dict(self.updates)}

    def _fit(self, name, errors):
        self._cost[name] = FORGETTING * self._cost[name] + np.asarray(errors) ** 2
        self.estimates[name] = float(PARAMETERS[name][int(np.argmin(self._cost[name]))])
        self.updates[name] += 1

    def update(self, twin, opening, action, settled, *, pv_kwh, load_kwh, battery_capacity_kwh, ev_capacity_kwh):
        """Re-fit from one dispatched hour. Must be called before the thermal Twin assimilates it."""
        base = self.hypothesis()

        def predict(**override):
            return twin.predict(opening, action, replace(base, **override), pv_kwh=pv_kwh, load_kwh=load_kwh)

        if action.hvac > MIN_EXCITATION:
            self._fit('heating_scale', [predict(heating_scale=v).temperature_c - settled.temperature_c
                                        for v in PARAMETERS['heating_scale']])
        elif action.hvac < -MIN_EXCITATION:
            self._fit('cooling_scale', [predict(cooling_scale=v).temperature_c - settled.temperature_c
                                        for v in PARAMETERS['cooling_scale']])
        # Electrical devices: reuse one thermal prediction (they do not affect temperature).
        temperature = twin.predict(opening, HomeAction(action.hvac, 0., 0.), base, pv_kwh=pv_kwh,
                                   load_kwh=load_kwh).temperature_c
        thermal = dict(thermal_value=temperature, pv_kwh=pv_kwh, load_kwh=load_kwh)
        if opening.ev_connected and settled.ev_connected and action.ev > MIN_EXCITATION:
            measured = settled.ev_soc * ev_capacity_kwh
            self._fit('ev_power_scale', [twin.predict(opening, action, replace(base, ev_power_scale=v), **thermal)
                                         .ev_kwh - measured for v in PARAMETERS['ev_power_scale']])
        measured_battery = settled.battery_soc * battery_capacity_kwh
        if action.battery < -MIN_EXCITATION:
            self._fit('battery_discharge_scale', [
                twin.predict(opening, action, replace(base, battery_discharge_scale=v), **thermal).battery_kwh
                - measured_battery for v in PARAMETERS['battery_discharge_scale']])
        if abs(action.battery) > MIN_EXCITATION:
            self._fit('battery_efficiency_scale', [
                twin.predict(opening, action, replace(base, battery_efficiency_scale=v), **thermal).battery_kwh
                - measured_battery for v in PARAMETERS['battery_efficiency_scale']])
