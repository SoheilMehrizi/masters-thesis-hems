"""P1.6 executable checks of the pinned flat-interface episode contract."""
import hashlib
import json
from pathlib import Path
import subprocess
import traceback
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from hems_sim.simulation.environment import ROOT, configuration, load_schema, make_environment


def close(actual, expected):
    # Float32 observations/series; allow only representation-scale rounding.
    np.testing.assert_allclose(actual, expected, rtol=8*np.finfo(np.float32).eps, atol=8*np.finfo(np.float32).eps)


def check_window(config, thermal, start, end):
    cfg = dict(config, simulation_start_time_step=start, simulation_end_time_step=end)
    schema = load_schema(cfg, thermal)
    spec = schema['buildings'][cfg['building_id']]
    base = Path(schema['root_directory'])
    raw = pd.read_csv(base / spec['energy_simulation'])
    weather = pd.read_csv(base / spec['weather'])
    prices = pd.read_csv(base / spec['pricing']) if spec.get('pricing') else None
    env = make_environment(cfg, thermal)
    b = env.buildings[0]
    calls = []
    hook = b.dynamics.register_forward_hook(lambda *args: calls.append(int(b.time_step)))
    names = env.observation_names[0]
    actions = env.action_names[0]
    bounds = env.action_space[0]
    out_of_bounds = []
    mapped = set()

    def verify_observation(obs):
        t = b.time_step
        g = start+t
        previous = max(t-1, 0)
        assert len(obs) == 1 and len(obs[0]) == len(names) == env.observation_space[0].shape[0]
        assert len(set(names)) == len(names)
        assert np.isfinite(obs[0]).all()
        arr = np.asarray(obs[0], dtype=env.observation_space[0].dtype)
        outside = np.flatnonzero((arr < env.observation_space[0].low) | (arr > env.observation_space[0].high))
        out_of_bounds.extend(dict(local_step=t, name=names[i], value=float(arr[i]),
                                  low=float(env.observation_space[0].low[i]),
                                  high=float(env.observation_space[0].high[i])) for i in outside)
        expected = {}
        for name in names:
            if name in weather.columns:
                expected[name] = weather[name].iloc[g]
            elif prices is not None and name in prices.columns:
                expected[name] = prices[name].iloc[g]
            elif name in raw.columns and name not in ['solar_generation', 'indoor_dry_bulb_temperature']:
                expected[name] = raw[name].iloc[g]
        for name in ['net_electricity_consumption', 'cooling_electricity_consumption',
                     'heating_electricity_consumption', 'dhw_electricity_consumption',
                     'electrical_storage_electricity_consumption']:
            expected[name] = getattr(b, name)[previous]
        temperature = b.energy_simulation.indoor_dry_bulb_temperature[t]
        expected.update(indoor_dry_bulb_temperature=temperature,
                        solar_generation=abs(b.solar_generation[t]),
                        electrical_storage_soc=b.electrical_storage.soc[previous],
                        power_outage=b.power_outage_signal[t],
                        comfort_band=b.energy_simulation.comfort_band[t],
                        indoor_dry_bulb_temperature_cooling_delta=temperature-b.energy_simulation.indoor_dry_bulb_temperature_cooling_set_point[t],
                        indoor_dry_bulb_temperature_heating_delta=temperature-b.energy_simulation.indoor_dry_bulb_temperature_heating_set_point[t])
        if not thermal:
            charger = b.electric_vehicle_chargers[0]
            ev = charger.connected_electric_vehicle
            prefix = 'connected_electric_vehicle_at_charger_audit_charger_'
            expected['electric_vehicle_charger_audit_charger_connected_state'] = int(ev is not None)
            expected[prefix+'departure_time'] = charger.charger_simulation.electric_vehicle_departure_time[t] if ev else -1
            expected[prefix+'required_soc_departure'] = charger.charger_simulation.electric_vehicle_required_soc_departure[t] if ev else -.1
            # Arrival is a current exogenous state; otherwise expose the last controlled SOC.
            idx = t if ev and getattr(ev, '_arrival_soc_time_step', None) == t else previous
            expected[prefix+'soc'] = ev.battery.soc[idx] if ev else -.1
            expected[prefix+'battery_capacity'] = ev.battery.capacity if ev else -1
        for i, name in enumerate(names):
            assert name in expected, f'Unmapped observation: {name}'
            close(obs[0][i], expected[name])
            mapped.add(name)

    try:
        assert set(actions) == ({'electrical_storage', 'cooling_or_heating_device'} |
                                (set() if thermal else {'electric_vehicle_storage_audit_charger'}))
        assert len(set(actions)) == len(actions) == bounds.shape[0]
        for i, name in enumerate(actions):
            close(bounds.low[i], 0 if name.startswith('electric_vehicle') else -1)
            close(bounds.high[i], 1)
        for action in [bounds.low, bounds.high, np.zeros(len(actions), dtype=bounds.dtype)]:
            assert bounds.contains(action)
        for i in range(len(actions)):
            for value in [float(bounds.low[i])-1e-3, float(bounds.high[i])+1e-3, np.nan, np.inf]:
                invalid = np.zeros(len(actions), dtype=bounds.dtype)
                invalid[i] = value
                assert not bounds.contains(invalid)
        repetitions = []
        for repeat in range(2):
            calls.clear()
            obs, _ = env.reset(seed=cfg['random_seed'])
            assert env.time_step == b.time_step == 0
            assert b.dynamics.lookback == 13 and not b.dynamics.training
            assert all(v is None for channel in b.dynamics._model_input for v in channel)
            assert all(np.count_nonzero(h.detach().numpy()) == 0 for h in b.dynamics._hidden_state)
            for column in ['indoor_dry_bulb_temperature', 'cooling_demand', 'heating_demand']:
                close(getattr(b.energy_simulation, column), raw[column].iloc[start:end+1].to_numpy())
            close(b.electrical_storage.soc[0], b.electrical_storage.initial_soc)
            verify_observation(obs)
            initial = obs
            rows = []
            for local in range(end-start):
                assert env.time_step == b.time_step == local
                dynamic = bool(b.simulate_dynamics)
                assert dynamic == (local >= 14)
                sign = 1 if (local // 4) % 2 == 0 else -1
                values = {'electrical_storage': .1*sign, 'cooling_or_heating_device': .2*sign,
                          'electric_vehicle_storage_audit_charger': .5}
                action = [values[n] for n in actions]
                assert bounds.contains(np.asarray(action, dtype=bounds.dtype))
                obs, reward, terminated, truncated, _ = env.step([action])
                assert np.isfinite(reward).all()
                assert not truncated and bool(terminated) == (local == end-start-1)
                heating = float(b.heating_demand[local])
                cooling = float(b.cooling_demand[local])
                if not dynamic:
                    close(heating, raw.heating_demand.iloc[start+local])
                    close(cooling, raw.cooling_demand.iloc[start+local])
                else:
                    close(cooling if sign > 0 else heating, 0.)
                    mode = int(raw.hvac_mode.iloc[start+local])
                    if (sign > 0 and mode in [2, 3]) or (sign < 0 and mode in [1, 3]):
                        assert (heating if sign > 0 else cooling) > 0
                storage = float(b.electrical_storage.energy_balance[local])
                assert storage*sign >= -1e-6
                prediction = local in calls
                assert prediction == (local >= 13)
                if prediction:
                    close(obs[0][names.index('indoor_dry_bulb_temperature')], b.energy_simulation.indoor_dry_bulb_temperature[local])
                    assert b.get_dynamics_input().shape == (13, 13)
                    assert np.isfinite(b.get_dynamics_input()).all()
                verify_observation(obs)
                rows.append(dict(local_step=local, global_step=start+local, dynamic_control=dynamic,
                                 prediction=prediction, actions=action, observations=obs, reward=reward,
                                 heating_kwh=heating, cooling_kwh=cooling, battery_balance_kwh=storage,
                                 terminated=bool(terminated), truncated=bool(truncated)))
            try:
                env.step([action])
            except RuntimeError:
                pass
            else:
                raise AssertionError('Post-terminal step accepted')
            repetitions.append(dict(initial=initial, rows=rows, prediction_steps=list(calls)))
        assert repetitions[0] == repetitions[1], 'Same-instance same-seed reset replay differs'
        assert not out_of_bounds, f'Observation bounds exceeded: {out_of_bounds[:3]}'
        return dict(scenario='frozen' if thermal else 'custom', window=[start, end],
                    action_names=actions, action_low=bounds.low.tolist(), action_high=bounds.high.tolist(),
                    observation_names=names, mapped_observations=len(mapped),
                    observation_bound_exceptions=out_of_bounds,
                    first_prediction_local_step=13 if end-start>13 else None,
                    first_dynamic_control_local_step=14 if end-start>14 else None,
                    reset_replay_exact=True, repeat_count=2, trace=repetitions[0])
    finally:
        hook.remove()
        env.close()


def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    assert subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() == config['expected_commit']
    assert not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    checks = []
    for thermal in [False, True]:
        for start, end in [(0, 48), (4344, 4392), (8687, 8759), (0, 13), (0, 14), (0, 15)]:
            name = f'{"frozen" if thermal else "custom"}_{start}_{end}'
            try:
                evidence = check_window(config, thermal, start, end)
                checks.append(dict(check=name, status='PASS', evidence=evidence))
                print(f'PASS {name}', flush=True)
            except Exception as error:
                checks.append(dict(check=name, status='FAIL', error=str(error), traceback=traceback.format_exc()))
                print(f'FAIL {name}: {error}', flush=True)
    for thermal in [False, True]:
        load_schema(config, thermal)
    result = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), checks=checks,
                  configuration=config, source_commit=config['expected_commit'],
                  validator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  limitations=['Sampled fixed windows, flat interface, hourly resolution, CPU and explicit reset seed only.',
                               'Observation space exceptions are reported separately; bounds are not physical safety limits.',
                               'No civil timezone, forecast issue-time, full-year, optimizer or KPI validation.'])
    path = ROOT / 'reports/setup/episode_contract_validation.json'
    path.write_text(json.dumps(result, indent=2, allow_nan=False,
                               default=lambda value: value.item() if isinstance(value, np.generic) else value.tolist()),
                    encoding='utf-8')
    print(f'{sum(c["status"] == "PASS" for c in checks)}/{len(checks)} passed; {path}', flush=True)
    return all(c['status'] == 'PASS' for c in checks)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
