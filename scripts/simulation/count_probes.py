"""Count executed probes of the full_active method (development windows, seed 2022)."""
from concurrent.futures import ProcessPoolExecutor
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

CONDITIONS = {'clean': {}, 'noise_high': dict(observation_noise=dict(temperature_c=.3, meter_kwh=.15, soc=.03,
                                                                       missing_response_probability=.2))}
SCENARIOS = ('healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge', 'battery_efficiency',
             'heating_capacity_065', 'cooling_capacity_035', 'battery_discharge_040', 'battery_efficiency_090')


def run(job):
    from hems_sim.experiments.home_runtime import run_home
    start, scenario, condition = job
    r = run_home(split='development', start=start, seed=2022, scenario=scenario, method='full_active', transitions=32,
                 tariff='tou', ev_profile='varied', **CONDITIONS[condition])
    devices = [d['probe']['device'] for d in r['decisions'] if (d.get('probe') or {}).get('status') == 'probe']
    reasons = [d['probe']['reason'] for d in r['decisions'] if d.get('probe')]
    return dict(start=start, scenario=scenario, condition=condition, probes=len(devices), devices=devices,
                evaluated_hours=len(reasons),
                passive_reasons={k: reasons.count(k) for k in set(reasons)})


def main():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    jobs = [(s, c, k) for s in split['physical_group_starts']['development'] for c in SCENARIOS for k in CONDITIONS]
    with ProcessPoolExecutor(2) as pool:
        rows = list(pool.map(run, jobs))
    by_condition = {}
    for k in CONDITIONS:
        sub = [r for r in rows if r['condition'] == k]
        reasons = {}
        for r in sub:
            for reason, n in r['passive_reasons'].items():
                reasons[reason] = reasons.get(reason, 0) + n
        by_condition[k] = dict(episodes=len(sub), episodes_with_probe=sum(r['probes'] > 0 for r in sub),
                               probes=sum(r['probes'] for r in sub),
                               evaluated_hours=sum(r['evaluated_hours'] for r in sub), **{f'reason:{a}': b for a, b in reasons.items()})
    (ROOT / 'reports/experiments/probe_usage.json').write_text(json.dumps(dict(by_condition=by_condition, runs=rows), indent=1) + '\n')
    print(json.dumps(by_condition, indent=1))


if __name__ == '__main__':
    main()
