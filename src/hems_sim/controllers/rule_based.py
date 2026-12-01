"""Deterministic one-interval rules for the development HEMS baseline."""

from math import isfinite

from hems_sim.simulation.benchmark_records import PUBLIC_OBSERVATIONS


METHOD_ID = 'rule-based-hems-v1'
HVAC = 'cooling_or_heating_device'
STORAGE = 'electrical_storage'
CHARGER = 'electric_vehicle_storage_audit_charger'
CONNECTED = 'electric_vehicle_charger_audit_charger_connected_state'
EV_SOC = 'connected_electric_vehicle_at_charger_audit_charger_soc'
TEMPERATURE = 'indoor_dry_bulb_temperature'
OUTDOOR = 'outdoor_dry_bulb_temperature'
HVAC_GAIN_PER_C = 0.05  # Signed normalized HVAC command per degree of error.
OUTDOOR_GAIN_PER_C = 0.02  # Approximate heat exchange with the outdoors.
ACTION_NAMES = (HVAC, STORAGE, CHARGER)


def decide(step, observation, contract, *, allowed_actions, hvac_gain=HVAC_GAIN_PER_C,
           outdoor_gain=OUTDOOR_GAIN_PER_C, derivative_gain=0., previous_temperature=None):
    """Use the current permitted measurements and the active confirmed contract.

    Gains default to the original v1 baseline. A calibration-tuned thermostat
    (configs/simulation/rule_baseline_v2.json) passes its own gains.
    """
    if not all(type(g) in (int, float) and isfinite(g) and g >= 0 for g in (hvac_gain, outdoor_gain, derivative_gain)):
        raise ValueError('Invalid rule gains')
    if set(observation) - set(PUBLIC_OBSERVATIONS) or not all(isfinite(v) for v in observation.values()):
        raise ValueError('Invalid controller observation')
    if set(allowed_actions) - set(ACTION_NAMES):
        raise ValueError('Unknown allowed action')
    target = contract['temperature_target_c']
    lower, upper = contract['occupied_band_c']
    ev_target = contract['ev_target_soc']
    if not (isfinite(lower) and isfinite(upper) and lower <= target <= upper and 0 <= ev_target <= 1):
        raise ValueError('Invalid confirmed preference targets')

    commands = dict.fromkeys(ACTION_NAMES, 0.0)
    temperature = observation.get(TEMPERATURE)
    if HVAC in allowed_actions and temperature is not None:
        outdoor = observation.get(OUTDOOR, target)
        demand = hvac_gain * (target - temperature) + outdoor_gain * (target - outdoor)
        if derivative_gain and previous_temperature is not None:
            # Damping on the last observed hourly change (PD thermostat).
            demand -= derivative_gain * (temperature - previous_temperature)
        if temperature <= lower:
            demand = max(0.0, demand)
        elif temperature >= upper:
            demand = min(0.0, demand)
        commands[HVAC] = max(-1.0, min(1.0, demand))
    soc = observation.get(EV_SOC)
    if (CHARGER in allowed_actions and step < contract['ev_departure_step']
            and observation.get(CONNECTED) == 1.0 and soc is not None and 0 <= soc < ev_target):
        commands[CHARGER] = 1.0
    # Preserve stationary reserve. PV and fixed loads require no commands.
    return commands
