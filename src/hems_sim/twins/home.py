"""Finite, one-hour whole-home candidate Twin with explicit model assumptions."""
from dataclasses import dataclass
from math import sqrt, isfinite
import numpy as np

from .operational import battery_transfer


@dataclass(frozen=True)
class HomeAction:
    hvac: float = 0.
    battery: float = 0.
    ev: float = 0.

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.hvac, self.battery, self.ev)) or not (
                -1 <= self.hvac <= 1 and -1 <= self.battery <= 1 and 0 <= self.ev <= 1):
            raise ValueError('Invalid normalized home command')


@dataclass(frozen=True)
class HomeHypothesis:
    name: str = 'nominal'
    causes: tuple[str, ...] = ()
    heating_scale: float = 1.
    cooling_scale: float = 1.
    ev_power_scale: float = 1.
    battery_discharge_scale: float = 1.
    battery_efficiency_scale: float = 1.
    thermal_offset_c: float = 0.


@dataclass(frozen=True)
class HomePrediction:
    temperature_c: float
    battery_kwh: float
    ev_kwh: float
    grid_kwh: float
    heating_kwh: float
    cooling_kwh: float
    battery_terminal_kwh: float
    ev_grid_kwh: float
    supported: bool


class HomeTwin:
    def __init__(self, thermal, *, ev_conversion=.85):
        self.thermal = thermal
        self.nominal = thermal.reference.nominal_parameters()
        self.ev_conversion = ev_conversion

    def predict(self, opening, action, hypothesis, *, pv_kwh, load_kwh, thermal_value=None):
        n = self.nominal
        heat = max(0., action.hvac) * n['hvac_heating']['nominal_power'] * hypothesis.heating_scale
        cool = max(0., -action.hvac) * n['hvac_cooling']['nominal_power'] * hypothesis.cooling_scale
        temp = thermal_value
        if temp is None:
            temp = self.thermal.predict(opening, heat, cool, offset_c=hypothesis.thermal_offset_c)
        battery = n['stationary_battery']
        energy = opening.battery_soc * battery['capacity']
        rating = battery['nominal_power']
        limit = rating * float(np.interp(opening.battery_soc, *np.asarray(battery['capacity_power_curve']).T))
        if action.battery < 0:
            limit *= hypothesis.battery_discharge_scale
        flow = min(abs(action.battery) * rating, limit) * (1 if action.battery >= 0 else -1)
        # Candidate boundary support excludes saturation instead of importing
        # hidden degraded capacity. Model error is checked after dispatch.
        stored = battery_transfer(battery, energy, flow, version_id=hypothesis.name,
                                  efficiency_scale=hypothesis.battery_efficiency_scale)
        supported = temp is not None and stored.status == 'predicted'
        after = stored.energy_after_kwh if stored.energy_after_kwh is not None else energy
        after *= 1 - battery['loss_coefficient']
        ev_grid = action.ev * n['ev_charger']['max_charging_power'] * hypothesis.ev_power_scale if opening.ev_connected else 0.
        ev = opening.ev_soc * n['ev_battery']['capacity'] + self.ev_conversion * ev_grid
        if ev > n['ev_battery']['capacity']:
            supported = False
        return HomePrediction(temp if temp is not None else opening.temperature_c, after, ev,
                              load_kwh - pv_kwh + heat + cool + flow + ev_grid,
                              heat, cool, flow, ev_grid, supported)
