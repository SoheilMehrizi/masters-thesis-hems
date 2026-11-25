"""Abrupt development-fixture changes on an isolated CityLearn instance."""

from math import isfinite


def inject(building, charger, mechanism, factor, step):
    """Apply one persistent change. Call once, before the onset action."""
    if not isfinite(factor) or not 0 < factor < 1:
        raise ValueError('Derating factor must be between zero and one')
    battery = building.electrical_storage
    if mechanism in ('heating', 'cooling'):
        device = getattr(building, f'{mechanism}_device')
        device.nominal_power *= factor
    elif mechanism == 'ev_power':
        charger.max_charging_power *= factor
    elif mechanism == 'pv_output':
        building.pv.nominal_power *= factor
        building._refresh_pv_generation_from(step)
    elif mechanism == 'battery_discharge':
        original = battery.get_max_output_power
        battery.get_max_output_power = lambda energy_init=None: factor * original(energy_init=energy_init)
    elif mechanism == 'battery_capacity':
        limit = battery.degraded_capacity * factor
        if battery.energy_init > limit:
            raise ValueError('Stored energy exceeds derated capacity')
        # Usable kWh is separate from the nominal denominator of native SOC.
        # Do not change capacity or force an artificial energy transfer.
        battery.capacity_history.append(limit)
    elif mechanism == 'battery_efficiency':
        curve = battery.power_efficiency_curve.copy()
        curve[1] *= factor ** 2
        battery.power_efficiency_curve = curve.T.tolist()
    else:
        raise ValueError(f'Unknown equipment mechanism: {mechanism}')


def install_thermal_mismatch(building, onset, normalized_bias):
    """Shift LSTM output in a separate predictive rollout from onset onward."""
    def shift(_module, _inputs, output):
        prediction, state = output
        if building.time_step >= onset:
            prediction = prediction + normalized_bias
        return prediction, state

    return building.dynamics.register_forward_hook(shift)
