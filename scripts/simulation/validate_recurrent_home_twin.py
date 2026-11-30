"""Check observation-reconstructed thermal prediction on non-test windows."""
import json
from hems_sim.paths import ROOT
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.recurrent import RecurrentThermalTwin


def validate():
    manifest = json.loads((ROOT / 'configs/simulation/benchmark_split_candidate_v1.json').read_text())
    rows = []
    for group in manifest['groups']:
        if group['split'] == 'test':
            continue
        start = group['start']
        env = make_environment(dict(configuration(), simulation_start_time_step=start,
                                    simulation_end_time_step=start + 32))
        try:
            observations, _ = env.reset(seed=2022)
            reference = ReferenceTwin()
            nominal = reference.nominal_parameters()
            twin = RecurrentThermalTwin(reference, start)
            opening = observe_home(env, observations, start=start)
            errors, prediction_errors, balances = [], [], []
            for local in range(31):
                command = (0., .2, -.2, .5, -.5)[local % 5] if local >= 14 else 0.
                heat = max(command, 0) * nominal['hvac_heating']['nominal_power']
                cool = max(-command, 0) * nominal['hvac_cooling']['nominal_power']
                prediction = twin.predict(opening, heat, cool)
                observations, _, _, _, _ = env.step([[command if name == 'cooling_or_heating_device'
                                                      else .1 if name == 'electrical_storage'
                                                      else .2 for name in env.action_names[0]]])
                settled = observe_home(env, observations, start=start)
                replay = twin.assimilate(opening, settled)
                if replay is not None:
                    errors.append(abs(replay - settled.temperature_c))
                if local >= 14:
                    prediction_errors.append(abs(prediction - settled.temperature_c))
                meters = dict(settled.meters)
                balances.append(abs(meters['grid_kwh'] - sum(meters[k] for k in (
                    'heating_kwh', 'cooling_kwh', 'battery_terminal_kwh', 'fixed_load_kwh', 'dhw_kwh',
                    'ev_grid_kwh')) + meters['pv_kwh']))
                opening = settled
            row = dict(split=group['split'], start=start, replay_max_abs_c=max(errors),
                       issue_time_max_abs_c=max(prediction_errors), ac_bus_max_abs_kwh=max(balances))
            print(row, flush=True)
            rows.append(row)
        finally:
            env.close()
    report = dict(scope='one-step nominal development parity, explicit exact simulator sensors',
                  held_out_used=False, rows=rows)
    destination = ROOT / 'reports/setup/recurrent_home_twin_validation.json'
    destination.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    assert all(row['replay_max_abs_c'] < 1e-4 and row['issue_time_max_abs_c'] < 1e-4
               and row['ac_bus_max_abs_kwh'] < 1e-5 for row in rows), report
    return report


if __name__ == '__main__':
    validate()
