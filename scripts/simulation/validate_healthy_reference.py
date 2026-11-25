"""Replay development fixtures for the healthy nominal plant (P2.1)."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone

import numpy as np

from hems_sim.simulation.environment import ROOT, configuration, load_schema, make_environment


def replay(config, fixture, case, *, include_evaluator_state=False, on_interval_start=None,
           before_action=None, after_action=None):
    start = case['start']
    steps = fixture['transitions']
    cfg = dict(config, random_seed=fixture['seed'], simulation_start_time_step=start,
               simulation_end_time_step=start + steps)
    schema = load_schema(cfg)
    assert not schema.get('robustness', {}).get('enabled', False)
    assert fixture['scenario'] == 'custom' and fixture['injected_events'] == []
    env = make_environment(cfg)
    try:
        observations, _ = env.reset(seed=fixture['seed'])
        initial = np.asarray(observations, dtype=float).tolist()
        building, = env.buildings
        ev, = env.electric_vehicles
        charger, = building.electric_vehicle_chargers
        battery = building.electrical_storage
        assert not env._robustness_service.enabled
        ratings = [building.cooling_device.nominal_power, building.heating_device.nominal_power,
                   building.pv.nominal_power, battery.nominal_power, battery.capacity,
                   charger.max_charging_power, ev.battery.capacity]
        assert ratings == [3.1479172706604004, 7.029416561126709, 10.08, 1.61, 9.899999999999999, 7.2, 40.0]
        names, = env.action_names
        space, = env.action_space
        policy = fixture['fixture_policy']
        rows = []
        for t in range(steps):
            assert env.time_step == t and not building.power_outage
            if on_interval_start is not None and t > 0:
                previous = t - 1
                on_interval_start(start+t, float(building.weather.outdoor_dry_bulb_temperature[previous]),
                                  -float(building.solar_generation[previous]),
                                  float(building.energy_simulation.non_shiftable_load[previous]))
            connected = charger.connected_electric_vehicle is ev
            commands = {'cooling_or_heating_device': case['hvac'],
                        'electrical_storage': policy['battery_fractions_by_day'][t//24],
                        'electric_vehicle_storage_audit_charger': policy['ev_charge_fraction'] if connected else 0.0}
            assert set(names) == set(commands)
            if before_action is not None:
                before_action(t, building, charger, commands)
            action = [commands[n] for n in names]
            assert space.contains(np.asarray(action, dtype=space.dtype))
            obs, reward, done, truncated, _ = env.step([action])
            assert np.isfinite(obs).all() and np.isfinite(reward).all()
            assert bool(done) == (t == steps-1) and not truncated
            net = float(building.net_electricity_consumption[t])
            ev_kwh = float(charger.electricity_consumption[t])
            pv_kwh = -float(building.solar_generation[t])
            loads = sum(float(getattr(building, name).electricity_consumption[t]) for name in (
                'cooling_device', 'heating_device', 'dhw_device', 'non_shiftable_load_device', 'electrical_storage'))
            residual = net - (loads + ev_kwh - pv_kwh)
            assert abs(residual) < 1e-5
            assert 0.0 <= ev_kwh <= 7.2 + 1e-5 and (connected or ev_kwh == 0)
            assert 0 <= battery.soc[t] <= 1.000001
            rows.append(dict(step=start+t, action=action, observation=np.asarray(obs, dtype=float).tolist(),
                             reward=np.asarray(reward, dtype=float).tolist(), net_kwh=net, ev_kwh=ev_kwh,
                             pv_kwh=pv_kwh, battery_kwh=float(battery.energy_balance[t]), residual_kwh=residual))
            if include_evaluator_state:
                rows[-1].update(occupied=bool(building.energy_simulation.occupant_count[t] > 0),
                                connected=connected, ev_soc_after=float(ev.battery.soc[t]) if connected else None)
            if after_action is not None:
                after_action(t, building, charger, rows[-1])
        assert max(r['pv_kwh'] for r in rows) > 0 and max(r['ev_kwh'] for r in rows) > 0
        if fixture.get('require_storage_cycle', True):
            assert min(r['battery_kwh'] for r in rows) < 0 < max(r['battery_kwh'] for r in rows)
        return dict(initial_observation=initial, action_names=names, observation_names=env.observation_names[0], rows=rows)
    finally:
        env.close()


def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    head = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    assert head == config['expected_commit']
    assert not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    path = ROOT / 'configs/simulation/healthy_reference_v1.json'
    fixture = json.loads(path.read_text(encoding='utf-8'))
    results = []
    for case in fixture['cases']:
        first = replay(config, fixture, case)
        assert first == replay(config, fixture, case), f"Replay differs: {case['id']}"
        residual = max(abs(r['residual_kwh']) for r in first['rows'])
        results.append(dict(case=case, status='PASS', replay_exact=True, max_residual_kwh=residual, trace=first))
        print(case['id'], 'PASS', residual, flush=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), simulator=config,
                  fixture=fixture, fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), results=results)
    (ROOT / 'reports/setup/healthy_reference_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
