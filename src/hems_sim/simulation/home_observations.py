"""Versioned sensor adapter for the hourly multi-device development controller.

Only current exogenous measurements and completed interval meters are exposed.
No future rows, device parameters, latent recurrent tensors or fault IDs cross
this boundary. Thermal output is a NOMINAL COP estimate, not a heat meter.
"""
from dataclasses import dataclass
from math import isfinite

from hems_sim.controllers.rule_based import TEMPERATURE, OUTDOOR, CONNECTED, EV_SOC
from .benchmark_records import observation_view


EXOGENOUS = ('month', 'day_type', 'hour', 'direct_solar_irradiance',
             'diffuse_solar_irradiance', OUTDOOR, 'occupant_count')
SENSOR_VERSION = 'home-meter-contract-v1'


@dataclass(frozen=True)
class HomeObservation:
    step: int
    temperature_c: float
    battery_soc: float
    ev_soc: float
    ev_connected: bool
    thermal_features: tuple[tuple[str, float], ...]
    # Every value here describes source step t-1 and arrives at t.
    meters: tuple[tuple[str, float], ...] = ()
    meter_source_step: int | None = None
    sensor_version: str = SENSOR_VERSION

    def __post_init__(self):
        values = (self.temperature_c, self.battery_soc, self.ev_soc,
                  *(value for _, value in self.thermal_features), *(value for _, value in self.meters))
        if (type(self.step) is not int or self.step < 0 or not all(isfinite(v) for v in values)
                or len(dict(self.thermal_features)) != len(self.thermal_features)
                or len(dict(self.meters)) != len(self.meters)
                or (bool(self.meters) != (self.meter_source_step is not None))
                or (self.meter_source_step is not None and self.meter_source_step != self.step - 1)):
            raise ValueError('Invalid home sensor timestamps or values')


def observe_home(env, observations, *, start):
    """Trusted measurement boundary; invoke at the current simulator boundary."""
    building, = env.buildings
    local = building.time_step
    public = observation_view(env.observation_names[0], observations[0])
    exogenous = building.observations(include_all=True, normalize=False,
                                     periodic_normalization=True, observation_names=list(EXOGENOUS))
    meters = {}
    if local:
        index = local - 1
        meters = {name: float(getattr(building, device).electricity_consumption[index]) for name, device in (
            ('heating_kwh', 'heating_device'), ('cooling_kwh', 'cooling_device'),
            ('battery_terminal_kwh', 'electrical_storage'), ('fixed_load_kwh', 'non_shiftable_load_device'),
            ('dhw_kwh', 'dhw_device'))}
        meters.update(pv_kwh=-float(building.solar_generation[index]),
                      settled_temperature_c=float(building.energy_simulation.indoor_dry_bulb_temperature[index]),
                      grid_kwh=float(building.net_electricity_consumption[index]),
                      ev_grid_kwh=sum(float(charger.electricity_consumption[index])
                                      for charger in building.electric_vehicle_chargers))
        charger, = building.electric_vehicle_chargers
        previous_ev = charger.past_connected_evs[index]
        if previous_ev is not None:
            # BMS SOC at the completed interval, before a departure clears the
            # next connection observation. No degraded capacity is exposed.
            meters['ev_end_soc'] = float(previous_ev.battery.soc[index])
    return HomeObservation(start + local, public[TEMPERATURE], public['electrical_storage_soc'],
                           public[EV_SOC], public[CONNECTED] == 1,
                           tuple(sorted((key, float(value)) for key, value in exogenous.items())),
                           tuple(sorted(meters.items())), start + local - 1 if local else None)


def nominal_cop(parameters, outdoor, *, heating):
    # Frozen Carnot model, matching the pinned HeatPump without constructing a
    # randomizable device or accessing the plant's current parameters.
    target = parameters['target_heating_temperature' if heating else 'target_cooling_temperature']
    denominator = target - outdoor if heating else outdoor - target
    cop = parameters['efficiency'] * (target + 273.15) / denominator if denominator else 20.
    return 20. if cop < 0 or cop > 20 else cop


def completed_thermal_features(opening, settled, nominal):
    """Reconstruct a completed feature row from meters and nominal COP physics."""
    if settled.step != opening.step + 1 or settled.meter_source_step != opening.step:
        raise ValueError('Thermal measurement pair is not consecutive')
    features, meters = dict(opening.thermal_features), dict(settled.meters)
    outdoor = features[OUTDOOR]
    for mode in ('heating', 'cooling'):
        features[mode + '_demand'] = meters[mode + '_kwh'] * nominal_cop(
            nominal['hvac_' + mode], outdoor, heating=mode == 'heating')
    features[TEMPERATURE] = meters['settled_temperature_c']
    return features
