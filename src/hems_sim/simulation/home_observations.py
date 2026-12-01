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


NOISE_KEYS = ('temperature_c', 'meter_kwh', 'soc', 'missing_response_probability')
RESPONSE_METERS = ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh')


def validate_noise(noise):
    if noise is None:
        return None
    if set(noise) - set(NOISE_KEYS) or any(type(noise.get(k, 0.)) not in (int, float) or not isfinite(noise.get(k, 0.))
                                           or noise.get(k, 0.) < 0 for k in NOISE_KEYS) \
            or noise.get('missing_response_probability', 0.) > 1:
        raise ValueError('Invalid observation-noise condition')
    return {k: float(noise.get(k, 0.)) for k in NOISE_KEYS}


def corrupt(observation, rng, noise):
    """Controller-side sensor model: Gaussian errors on readings, never on scoring.

    Temperatures get N(0, temperature_c), completed-interval meters N(0, meter_kwh)
    and states of charge N(0, soc) clipped to [0, 1]. Exogenous weather and
    occupancy features are published data and stay exact. Returns a new
    observation with the same timestamps.
    """
    if noise is None:
        return observation
    from dataclasses import replace

    def soc(value):
        return min(1., max(0., value + rng.normal(0., noise['soc'])))

    meters = []
    for key, value in observation.meters:
        if key == 'settled_temperature_c':
            value = value + rng.normal(0., noise['temperature_c'])
        elif key == 'ev_end_soc':
            value = soc(value)
        else:
            value = value + rng.normal(0., noise['meter_kwh'])
        meters.append((key, float(value)))
    return replace(observation, temperature_c=float(observation.temperature_c + rng.normal(0., noise['temperature_c'])),
                   battery_soc=float(soc(observation.battery_soc)),
                   ev_soc=float(soc(observation.ev_soc)) if observation.ev_connected else observation.ev_soc,
                   meters=tuple(meters))


def without_response_meters(observation):
    """The same observation with the diagnostic response meters missing."""
    from dataclasses import replace
    return replace(observation, meters=tuple((k, v) for k, v in observation.meters if k not in RESPONSE_METERS))
