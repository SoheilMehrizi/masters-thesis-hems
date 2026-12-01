"""Tune the conventional thermostat baseline on CALIBRATION windows only.

A fair conventional comparator: the same rule structure as rule-based-hems-v1
with its proportional gains chosen by grid search. Selection: lowest mean
comfort violation, then lowest mean cost. Development/test windows unused.
Writes configs/simulation/rule_baseline_v2.json and reports/setup/rule_baseline_tuning.json.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

WINDOWS = tuple(json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())['physical_group_starts']['calibration'])
SCENARIOS = ('healthy', 'heating_capacity', 'cooling_capacity', 'heating_capacity_065', 'occupied_temperature_update')
GRID = list(product((.05, .1, .2, .4), (0., .02, .05), (0., .2, .4, .8)))


def run(job):
    from hems_sim.experiments.home_runtime import run_home
    hvac, outdoor, derivative, start, scenario = job
    r = run_home(split='calibration', start=start, seed=2022, scenario=scenario, method='rule_based_tuned',
                 transitions=32, tariff='tou', workflow={'rule_gains': {'hvac_gain': hvac, 'outdoor_gain': outdoor, 'derivative_gain': derivative}})
    return r['metrics']['comfort_degree_hours'], r['metrics']['energy_cost']


def main():
    jobs = [(h, o, d, s, c) for (h, o, d) in GRID for s in WINDOWS for c in SCENARIOS]
    with ProcessPoolExecutor(2) as pool:
        results = list(pool.map(run, jobs, chunksize=4))
    table = {}
    for (h, o, d, *_), (comfort, cost) in zip(jobs, results):
        row = table.setdefault((h, o, d), [0., 0., 0])
        row[0] += comfort; row[1] += cost; row[2] += 1
    means = {k: dict(hvac_gain=k[0], outdoor_gain=k[1], derivative_gain=k[2], comfort=v[0] / v[2], cost=v[1] / v[2]) for k, v in table.items()}
    chosen = min(means.values(), key=lambda m: (round(m['comfort'], 6), m['cost']))
    config = dict(version='rule-based-hems-v2-tuned', status='calibration_selected',
                  gains=dict(hvac_gain=chosen['hvac_gain'], outdoor_gain=chosen['outdoor_gain'],
                             derivative_gain=chosen['derivative_gain']),
                  original=dict(hvac_gain=.05, outdoor_gain=.02, derivative_gain=0.), evidence='reports/setup/rule_baseline_tuning.json',
                  selection='lowest calibration comfort violation, then cost; calibration windows only')
    (ROOT / 'configs/simulation/rule_baseline_v2.json').write_text(json.dumps(config, indent=2) + '\n')
    (ROOT / 'reports/setup/rule_baseline_tuning.json').write_text(json.dumps(dict(
        windows=WINDOWS, scenarios=SCENARIOS, grid=list(means.values()), chosen=chosen), indent=1) + '\n')
    print('chosen', chosen, 'original', means[(.05, .02, 0.)])


if __name__ == '__main__':
    main()
