"""Development experiment campaign for the results notebook.

Runs whole-home episodes on approved NON-TEST windows only and stores a compact
per-run summary (metrics, per-interval trajectory, per-decision diagnosis and
ranking) under outputs/campaign/<campaign>/. Every assigned run is kept, failed
runs included. The test split is never executed (run_home enforces this).

Fit windows are excluded from method evaluation because the Bayesian baseline is
fitted on them. Evaluation uses calibration (spring) and development (summer)
windows; season is reported as a factor, never confounded with method because
all methods are paired on the same window, seed and scenario.

    python scripts/simulation/run_campaign.py --workers 2
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
import os
import time

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('MKL_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

ALL_SCENARIOS = (
    'healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'unmodeled_ev_power', 'pv_output',
    'battery_discharge', 'battery_efficiency', 'battery_capacity', 'heating_capacity_065', 'cooling_capacity_035',
    'battery_discharge_040', 'battery_efficiency_090', 'heating_and_ev', 'cooling_and_battery', 'pv_overforecast',
    'fixed_load_underforecast', 'occupied_temperature_update', 'earlier_ev_deadline', 'no_delivery', 'stale_plan')
CATALOGUE_FAULTS = ('heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge', 'battery_efficiency',
                    'cooling_and_battery')
# 'full_causal' is the full workflow with posterior-support candidate generation.
MAIN_METHODS = ('full', 'full_causal', 'full_robust', 'diagnosis_free', 'optimizer_only', 'no_twin_ranking',
                'rule_based', 'rule_diagnosis', 'bayesian_diagnosis')


def windows(splits):
    config = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    return [(split, start) for split in splits for start in config['physical_group_starts'][split]]


def plan():
    jobs = []
    evaluation = windows(('calibration', 'development'))
    for split, start in evaluation:
        for scenario in ALL_SCENARIOS:
            for method in MAIN_METHODS:
                jobs.append(dict(study='main', split=split, start=start, seed=2022, scenario=scenario,
                                 method=method, tariff='tou', onset_step=16))
    development = windows(('development',))
    for split, start in evaluation:  # seed replication for the core contrasts
        for scenario in ALL_SCENARIOS:
            for method in ('full', 'full_causal', 'diagnosis_free', 'rule_based'):
                jobs.append(dict(study='seed', split=split, start=start, seed=2023, scenario=scenario,
                                 method=method, tariff='tou', onset_step=16))
    for split, start in evaluation:  # fault-timing sensitivity
        for scenario in CATALOGUE_FAULTS:
            for onset in (20, 24):
                for method in ('full', 'full_causal', 'diagnosis_free'):
                    jobs.append(dict(study='onset', split=split, start=start, seed=2022, scenario=scenario,
                                     method=method, tariff='tou', onset_step=onset))
    for split, start in evaluation:  # tariff ablation
        for scenario in ('healthy', 'battery_efficiency', 'battery_discharge', 'ev_power'):
            for method in ('full', 'optimizer_only', 'rule_based'):
                jobs.append(dict(study='tariff', split=split, start=start, seed=2022, scenario=scenario,
                                 method=method, tariff='flat', onset_step=16))
    for job in jobs:
        job['id'] = sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()[:20]
    return jobs


def compact(run):
    rows = [dict(local=row['local_step'], scored=row['scored'], action=row['action'],
                 temperature=row['settled']['temperature_c'], battery_soc=row['settled']['battery_soc'],
                 ev_soc=row['settled']['ev_soc'], ev_connected=row['settled']['ev_connected'],
                 comfort=row['comfort_degree_hours'], cost=row['energy_cost'], price=row.get('price'),
                 grid=row['grid_kwh'], ev_shortfall=row['ev_shortfall_kwh'], fallback=row['fallback'],
                 outdoor=dict(row['opening']['thermal_features']).get('outdoor_dry_bulb_temperature'),
                 elapsed=row['elapsed_seconds'])
            for row in run['rows']]
    decisions = []
    for decision in run['decisions']:
        diagnosis = decision.get('following_diagnosis') or {}
        decisions.append(dict(local=decision['local_step'], selection=decision.get('selection'),
                              fallback=decision.get('fallback'),
                              status=diagnosis.get('status'), causes=diagnosis.get('causes'),
                              equivalence_class=diagnosis.get('equivalence_class'),
                              unverified=diagnosis.get('unverified_mechanisms'),
                              probabilities=diagnosis.get('probabilities'),
                              aggregation=decision.get('ranking_aggregation'),
                              generators=sorted(set((decision.get('candidate_generators') or {}).values())),
                              candidates=len(decision.get('candidates') or []),
                              model_events=len(decision.get('model_events') or [])))
    metrics = {k: v for k, v in run['metrics'].items() if not isinstance(v, (list, dict))}
    return dict(metrics=metrics, rows=rows, decisions=decisions, contract=run['contract'],
                contract_history=run['contract_history'], evaluator=run['evaluator'])


def execute(job):
    from hems_sim.experiments.home_runtime import run_home
    method = job['method']
    options = dict(split=job['split'], start=job['start'], seed=job['seed'], scenario=job['scenario'],
                   transitions=32, tariff=job['tariff'], onset_step=job['onset_step'])
    if method == 'full_causal':
        options.update(method='full', candidate_generation='posterior_support')
    else:
        options.update(method=method)
    began = time.monotonic()
    try:
        result = dict(job, status='completed', **compact(run_home(**options)))
    except Exception as error:  # failures stay in the denominator
        result = dict(job, status='failed', error=type(error).__name__ + ': ' + str(error))
    result['wall_seconds'] = time.monotonic() - began
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--campaign', default='campaign_v1')
    parser.add_argument('--studies', default='main,seed,onset,tariff')
    args = parser.parse_args()
    output = ROOT / 'outputs/campaign' / args.campaign
    output.mkdir(parents=True, exist_ok=True)
    studies = set(args.studies.split(','))
    jobs = [job for job in plan() if job['study'] in studies and not (output / f"{job['id']}.json").exists()]
    print(f'{len(jobs)} runs to execute', flush=True)
    done = 0
    with ProcessPoolExecutor(args.workers) as pool:
        for future in as_completed([pool.submit(execute, job) for job in jobs]):
            result = future.result()
            (output / f"{result['id']}.json").write_text(json.dumps(result, allow_nan=False), encoding='utf-8')
            done += 1
            if done % 50 == 0 or result['status'] != 'completed':
                print(done, result['study'], result['method'], result['scenario'], result['status'],
                      result.get('error', ''), flush=True)
    print('finished', done, flush=True)


if __name__ == '__main__':
    main()
