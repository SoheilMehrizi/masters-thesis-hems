"""P1.5: audit synthetic inputs and replay charging witnesses without edits."""
import hashlib
import json
import subprocess
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from hems_sim.simulation.environment import ROOT, configuration, load_schema, make_environment


def main():
    config = configuration()
    schema = load_schema(config)
    base = ROOT / 'data/recovered/custom_alameda'
    building = pd.read_csv(base / 'building.csv')
    schedule = pd.read_csv(base / 'ev_schedule.csv')
    tariff = pd.read_csv(base / 'synthetic_tariff.csv')
    checks, runs = [], []

    def check(name, fn):
        try:
            evidence = fn()
            checks.append(dict(check=name, status='PASS', evidence=evidence))
            print(f'PASS {name}', flush=True)
        except Exception as error:
            checks.append(dict(check=name, status='FAIL', error=str(error), traceback=traceback.format_exc()))
            print(f'FAIL {name}: {error}', flush=True)

    def annual_inputs():
        assert len(building) == len(schedule) == len(tariff) == 8760
        np.testing.assert_array_equal(building.hour, np.tile(np.arange(1, 25), 365))
        assert schema['seconds_per_time_step'] == 3600
        battery = schema['electric_vehicles_def']['Audit_EV_1']['battery']['attributes']
        assert battery['capacity'] == 40. and battery['nominal_power'] == 7.2
        assert battery['initial_soc'] == .25 and battery['efficiency'] == .95
        charger = schema['buildings'][config['building_id']]['chargers']['audit_charger']['attributes']
        assert charger['max_charging_power'] == 7.2 and charger['efficiency'] == .95
        assert charger['max_discharging_power'] == 0.
        hours = building.hour.to_numpy() % 24
        home = (hours >= 18) | (hours < 8)
        incoming = hours == 17
        expected = pd.DataFrame({
            'electric_vehicle_charger_state': np.where(home, 1, np.where(incoming, 2, 0)),
            'electric_vehicle_id': np.where(home | incoming, 'Audit_EV_1', np.nan),
            'electric_vehicle_departure_time': np.where(home, (8-hours) % 24, np.nan),
            'electric_vehicle_required_soc_departure': np.where(home, 80., np.nan),
            'electric_vehicle_estimated_arrival_time': np.where(incoming, 1., np.nan),
            'electric_vehicle_estimated_soc_arrival': np.where(incoming | (hours == 18), 30., np.nan),
        })
        expected['electric_vehicle_id'] = expected['electric_vehicle_id'].replace('nan', np.nan)
        pd.testing.assert_frame_equal(schedule, expected, check_dtype=False)
        prices = np.where((hours >= 16) & (hours < 21), .35, .18)
        np.testing.assert_array_equal(tariff.electricity_pricing, prices)
        for j, horizon in enumerate([6, 12, 24], 1):
            np.testing.assert_array_equal(tariff[f'electricity_pricing_predicted_{j}'],
                                          prices[np.minimum(np.arange(8760)+horizon, 8759)])
        state = schedule.electric_vehicle_charger_state.to_numpy()
        departures = np.flatnonzero((state[:-1] == 1) & (state[1:] != 1)) + 1
        arrivals = np.flatnonzero((state[1:] == 1) & (state[:-1] != 1)) + 1
        assert len(departures) == len(arrivals) == 365
        assert departures[0] == 7 and arrivals[-1] == 8753
        for arrival in arrivals[:-1]:
            departure = departures[departures > arrival][0]
            assert departure - arrival == 14
            assert int((prices[arrival:departure] == .18).sum()) == 11
            np.testing.assert_array_equal(schedule.electric_vehicle_departure_time.iloc[arrival:departure],
                                          np.arange(14, 0, -1))
        return dict(rows=8760, connected_rows=int(home.sum()), incoming_rows=int(incoming.sum()),
                    departure_boundaries=departures.tolist(), arrival_boundaries=arrivals.tolist(),
                    complete_sessions=364, first_partial_connected_hours=7, last_partial_connected_hours=7,
                    peak_rows=int((prices == .35).sum()), offpeak_rows=int((prices == .18).sum()),
                    peak_labels=[16, 17, 18, 19, 20], forecast_tail='clamped to final row; not wrapped',
                    complete_session_hours=14, complete_session_offpeak_hours=11)

    def replay(start, end, policy):
        cfg = dict(config, simulation_start_time_step=start, simulation_end_time_step=end)
        env = make_environment(cfg)
        trace, departures = [], []
        try:
            obs, _ = env.reset(seed=cfg['random_seed'])
            b = env.buildings[0]
            ev = env.electric_vehicles[0]
            charger = b.electric_vehicle_chargers[0]
            names = env.action_names[0]
            assert 'electric_vehicle_storage_audit_charger' in names
            assert env.seconds_per_time_step == 3600
            for local in range(end-start):
                global_step = start + local
                assert env.time_step == local
                expected_state = int(schedule.electric_vehicle_charger_state.iloc[global_step])
                assert (charger.connected_electric_vehicle is ev) == (expected_state == 1)
                assert (charger.incoming_electric_vehicle is ev) == (expected_state == 2)
                for col in tariff.columns:
                    index = env.observation_names[0].index(col)
                    np.testing.assert_allclose(obs[0][index], tariff[col].iloc[global_step], rtol=0, atol=1e-7)
                if expected_state == 1:
                    np.testing.assert_allclose(charger.charger_simulation.electric_vehicle_required_soc_departure[local],
                                               .8, rtol=0, atol=1e-7)
                    assert charger.charger_simulation.electric_vehicle_departure_time[local] == schedule.electric_vehicle_departure_time.iloc[global_step]
                if int(building.hour.iloc[global_step]) == 18:
                    np.testing.assert_allclose(ev.battery.soc[local], .3, rtol=0, atol=1e-7)
                price = float(tariff.electricity_pricing.iloc[global_step])
                command = float(policy == 'maximum' or (policy == 'offpeak' and price == .18))
                action = [command if n == 'electric_vehicle_storage_audit_charger' else 0. for n in names]
                assert env.action_space[0].contains(np.asarray(action, dtype=env.action_space[0].dtype))
                obs, _, terminated, truncated, _ = env.step([action])
                soc = float(ev.battery.soc[local])
                energy = float(charger.electricity_consumption[local])
                assert np.isfinite(soc) and np.isfinite(energy)
                assert -1e-7 <= energy <= 7.2 + 1e-6
                if expected_state != 1 or command == 0:
                    assert abs(energy) < 1e-7
                row = dict(global_step=global_step, hour_label=int(building.hour.iloc[global_step]),
                           state=expected_state, command=command, soc_after=soc,
                           charger_kwh=energy, tariff=price)
                trace.append(row)
                if expected_state == 1 and schedule.electric_vehicle_charger_state.iloc[global_step+1] != 1:
                    departures.append(dict(last_connected_step=global_step, departure_step=global_step+1,
                                           soc=soc, target=.8, met=soc >= .8))
                assert not truncated
                assert bool(terminated) == (local == end-start-1)
            assert departures
            assert all(d['met'] == (policy != 'zero') for d in departures), departures
            result = dict(window=[start, end], policy=policy, departures=departures,
                          charger_kwh=sum(r['charger_kwh'] for r in trace),
                          charger_cost=sum(r['charger_kwh']*r['tariff'] for r in trace), trace=trace)
            runs.append(result)
            return {k: v for k, v in result.items() if k != 'trace'}
        finally:
            env.close()

    def provenance():
        source = ROOT / config['citylearn_source']
        head = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
        assert head == config['expected_commit']
        assert not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
        return dict(commit=head, files={n: hashlib.sha256((base/n).read_bytes()).hexdigest()
                    for n in ['schema.json', 'building.csv', 'ev_schedule.csv', 'synthetic_tariff.csv']})

    check('provenance', provenance)
    check('annual_schedule_tariff_and_forecast_boundaries', annual_inputs)
    for start, end in [(0, 72), (4344, 4416), (8687, 8759)]:
        for policy in ['maximum', 'offpeak', 'zero']:
            check(f'window_{start}_{end}_{policy}', lambda s=start, e=end, p=policy: replay(s, e, p))
    load_schema(config)
    result = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), checks=checks, runs=runs,
                  episode_seed=config['random_seed'],
                  validator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  scope='Full annual input audit plus sampled simulator charging witnesses and zero-charge controls.',
                  limitations=['Civil timezone and hour-start/hour-end mapping remain unverified.',
                               'Sampled windows are not a continuous full-year EV rollout.',
                               'Forecast columns are synthetic future-price lookups, with end-of-year clamping.',
                               'No controller optimization, real tariff validation or real driving validation.'])
    path = ROOT / 'reports/setup/ev_tariff_validation.json'
    path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(f'{sum(c["status"] == "PASS" for c in checks)}/{len(checks)} passed; {path}', flush=True)
    return all(c['status'] == 'PASS' for c in checks)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
