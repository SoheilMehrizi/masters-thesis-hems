"""Re-fit every house-specific parameter for one multi-building house (2026-12-02).

Same rules as the reference-house scripts, applied to the house's own windows:

1. Bayesian baseline: static Gaussian residual scales fitted on the FIT windows
   (as fit_bayes_baseline.py: 8 catalogue states, fit windows x seeds).
2. SCM disposition: stage-C fixed-evidence replay on the CALIBRATION windows (as
   calibrate_workflow.py / calibrate_noise_policy.py): grid over scale multiplier,
   unknown weight and minimum probability; maximize hour-level correctness among
   policies with zero false alarms.
3. Rule-based HEMS gains: grid search on the CALIBRATION windows (as
   tune_rule_baseline.py, reduced grid): lowest comfort violation, then cost.

Development and test windows are never executed; held-out test houses are refused.
Workflow design choices (candidate generation, tolerances, tariff look-ahead) stay
global (causal_intervention_v3). Writes
configs/simulation/buildings/<id>.calibration.json and reports/setup/houses/<id>.json.

    python scripts/simulation/calibrate_house.py <building_id> [--workers 2]
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
import calibrate_workflow as cw  # noqa: E402
from fit_bayes_baseline import SCENARIOS as BAYES_SCENARIOS, STATES  # noqa: E402

SPLIT = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
RULE_GRID = list(product((.05, .1, .2, .4), (0., .02, .05)))
RULE_SCENARIOS = ('healthy', 'heating_capacity', 'cooling_capacity')
SCM_GRID = list(product((1., 2., 5., 10., 20., 50.), (-4., -8., -12., -20.), (.59, .75, .9)))


def bayes_job(job):
    from hems_sim.experiments.home_runtime import run_home
    from hems_sim.diagnosis.home_online import response_record
    building, start, seed, label, capacity = job
    run = run_home(split='fit', start=start, seed=seed, scenario=BAYES_SCENARIOS[label], transitions=32,
                   capture_responses=True, building=building, allow_uncalibrated=True)
    onset = run['evaluator'].get('onset_step', 16)
    records, unsupported = [], 0
    for row in run['rows']:
        if not row['scored']:
            continue
        record = response_record(row, split='fit', group=f'fit:{start}',
                                 label=label if row['local_step'] >= onset else 'nominal', states=STATES,
                                 capacity=capacity)
        if record is None:
            unsupported += 1
        else:
            records.append(record)
    return records, unsupported


def scm_job(job):
    from hems_sim.experiments.home_runtime import run_home
    building, start, scenario = job
    run = run_home(split='calibration', start=start, seed=2022, scenario=scenario, method='full', transitions=32,
                   tariff='tou', capture_responses=True, building=building, allow_uncalibrated=True)
    return [dict(opening=x['opening'], settled=x.get('controller_settled') or x['settled'], local=x['local_step'],
                 predictions=x['response_predictions']) for x in run['rows'] if x['scored']]


def rule_job(job):
    from hems_sim.experiments.home_runtime import run_home
    building, hvac, outdoor, start, scenario = job
    run = run_home(split='calibration', start=start, seed=2022, scenario=scenario, method='rule_based_tuned',
                   transitions=32, tariff='tou', building=building, allow_uncalibrated=True,
                   workflow={'rule_gains': {'hvac_gain': hvac, 'outdoor_gain': outdoor, 'derivative_gain': 0.}})
    return run['metrics']['comfort_degree_hours'], run['metrics']['energy_cost']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('building')
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    from hems_sim.simulation.buildings import building_context
    from hems_sim.twins.reference import ReferenceTwin
    from hems_sim.diagnosis.bayes_baseline import fit_gaussian_scales
    house = building_context(args.building)  # refuses held-out test houses
    capacity = ReferenceTwin(house['twin_manifest']).nominal_parameters()['stationary_battery']['capacity']
    fit_jobs = [(args.building, start, seed, label, capacity) for start in SPLIT['physical_group_starts']['fit']
                for seed in SPLIT['seeds'] for label in STATES]
    scm_jobs = [(args.building, start, scenario) for start, scenario in product(cw.WINDOWS, cw.SCENARIOS)]
    rule_jobs = [(args.building, h, o, start, scenario) for (h, o) in RULE_GRID for start in cw.WINDOWS
                 for scenario in RULE_SCENARIOS]
    with ProcessPoolExecutor(args.workers) as pool:
        fitted = list(pool.map(bayes_job, fit_jobs, chunksize=2))
        traces = dict(zip([(s, c) for _, s, c in scm_jobs], pool.map(scm_job, scm_jobs, chunksize=2)))
        rules = list(pool.map(rule_job, rule_jobs, chunksize=4))

    records = [r for rows, _ in fitted for r in rows]
    bayes = fit_gaussian_scales(records, STATES)
    bayes['version'] = sha256(json.dumps(bayes, sort_keys=True).encode()).hexdigest()
    bayes['building'] = args.building

    grid = {}
    for multiplier, unknown, probability in SCM_GRID:
        policy = dict(scale_multiplier=multiplier, unknown_log_weight=unknown, minimum_probability=probability,
                      minimum_margin=.1)
        grid[json.dumps(policy, sort_keys=True)] = dict(policy=policy,
                                                        **cw.replay_scores(traces, policy, capacity=capacity))
    eligible = [k for k, v in grid.items() if v['false_alarms'] == 0] or list(grid)
    chosen = max(eligible, key=lambda k: (round(grid[k]['accuracy'], 9), -grid[k]['false_alarms']))
    reference = grid[json.dumps(dict(scale_multiplier=1., unknown_log_weight=-20., minimum_probability=.59,
                                     minimum_margin=.1), sort_keys=True)]

    table = {}
    for (_, h, o, *_), (comfort, cost) in zip(rule_jobs, rules):
        row = table.setdefault((h, o), [0., 0., 0])
        row[0] += comfort
        row[1] += cost
        row[2] += 1
    means = [dict(hvac_gain=h, outdoor_gain=o, derivative_gain=0., comfort=c / n, cost=e / n)
             for (h, o), (c, e, n) in table.items()]
    rule = min(means, key=lambda m: (round(m['comfort'], 6), m['cost']))

    calibration = dict(building=args.building, climate=house['climate'], status='re-fitted per house',
                       scm_policy=grid[chosen]['policy'], bayes_policy=bayes,
                       rule_gains={k: rule[k] for k in ('hvac_gain', 'outdoor_gain', 'derivative_gain')},
                       evidence=f'reports/setup/houses/{args.building}.json', held_out_used=False)
    (ROOT / 'configs/simulation/buildings' / f'{args.building}.calibration.json').write_text(
        json.dumps(calibration, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'reports/setup/houses').mkdir(parents=True, exist_ok=True)
    receipt = dict(building=args.building, climate=house['climate'],
                   bayes=dict(records=len(records), unsupported=sum(u for _, u in fitted), runs=len(fit_jobs)),
                   scm=dict(chosen=grid[chosen], v3_reference_policy=reference, grid=list(grid.values()),
                            runs=len(scm_jobs)),
                   rule=dict(chosen=rule, grid=means, runs=len(rule_jobs)), held_out_used=False)
    (ROOT / 'reports/setup/houses' / f'{args.building}.json').write_text(json.dumps(receipt, indent=1) + '\n')
    print(args.building, '| SCM', grid[chosen]['policy'], round(grid[chosen]['accuracy'], 3),
          grid[chosen]['false_alarms'], '| v3 ref', round(reference['accuracy'], 3), reference['false_alarms'],
          '| rule', rule['hvac_gain'], rule['outdoor_gain'], round(rule['comfort'], 2), flush=True)


if __name__ == '__main__':
    main()
