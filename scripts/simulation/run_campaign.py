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
from itertools import product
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


def windows(splits, config_path='configs/simulation/stratified_split_v2.json'):
    config = json.loads((ROOT / config_path).read_text())
    return [(split, start) for split in splits for start in config['physical_group_starts'][split]]


NOISE = {
    'noise_low': dict(observation_noise=dict(temperature_c=.1, meter_kwh=.05, soc=.01, missing_response_probability=.05)),
    'noise_high': dict(observation_noise=dict(temperature_c=.3, meter_kwh=.15, soc=.03, missing_response_probability=.2)),
    'twin_mismatch': dict(twin_mismatch=dict(hvac_power=1.15, ev_conversion=.9, battery_efficiency=.95)),
}
# Sensor-aware SCM disposition, re-selected on CALIBRATION windows under each sensor model
# (scripts/simulation/calibrate_noise_policy.py). Same noise as the base condition.
AWARE = {'noise_low_aware': 'noise_low', 'noise_high_aware': 'noise_high'}

V2_METHODS = ('oracle_witness', 'full', 'full_active', 'full_causal', 'full_robust', 'no_twin_ranking', 'diagnosis_free', 'optimizer_only',
              'rule_diagnosis', 'bayesian_diagnosis', 'rule_based')
ROBUST_SCENARIOS = ('healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge',
                    'battery_efficiency', 'heating_and_ev', 'cooling_and_battery', 'unmodeled_ev_power',
                    'heating_capacity_065', 'cooling_capacity_035', 'battery_discharge_040', 'battery_efficiency_090')


V1_SPLIT = 'configs/simulation/notebook_study_candidate_v1.json'


def plan_v2():
    """Campaign v2: approved stratified development windows, both seeds, varied EV contracts."""
    jobs = []
    base = dict(split='development', tariff='tou', onset_step=16, ev_profile='varied', condition='clean')
    development = windows(('development',))
    for (split, start), seed in product(development, (2022, 2023)):
        for scenario in ALL_SCENARIOS:
            for method in V2_METHODS:
                jobs.append(dict(base, study='main', start=start, seed=seed, scenario=scenario, method=method))
        for condition in NOISE:
            for scenario in ROBUST_SCENARIOS:
                for method in ('oracle_witness', 'full', 'full_active', 'full_robust', 'diagnosis_free', 'bayesian_diagnosis'):
                    jobs.append(dict(base, study='robustness', condition=condition, start=start, seed=seed,
                                     scenario=scenario, method=method))
    for (split, start), seed in product(development, (2022, 2023)):
        for condition in AWARE:
            for scenario in ROBUST_SCENARIOS:
                for method in ('oracle_witness', 'full', 'full_robust'):
                    jobs.append(dict(base, study='sensor_aware', condition=condition, start=start, seed=seed,
                                     scenario=scenario, method=method))
    for split, start in development:
        for scenario in CATALOGUE_FAULTS:
            for onset in (20, 24):
                for method in ('oracle_witness', 'full', 'diagnosis_free'):
                    jobs.append(dict(base, study='onset', start=start, seed=2022, scenario=scenario, method=method,
                                     onset_step=onset))
        for scenario in ('healthy', 'battery_efficiency', 'battery_discharge', 'ev_power'):
            for method in ('full', 'optimizer_only', 'rule_based'):
                jobs.append(dict(base, study='tariff', condition='no_lookahead', start=start, seed=2022,
                                 scenario=scenario, method=method))
    # H-S1 (supplementary): conditional multi-step plans vs the same K-hour
    # look-ahead restricted to a single action; 'full' comes from the main
    # and robustness studies (same jobs, same seeds).
    for (split, start), seed in product(development, (2022, 2023)):
        for scenario in ALL_SCENARIOS:
            for method in ('full_lookahead', 'full_conditional'):
                jobs.append(dict(base, study='hs1', start=start, seed=seed, scenario=scenario, method=method))
        for scenario in ROBUST_SCENARIOS:
            for method in ('full_lookahead', 'full_conditional'):
                jobs.append(dict(base, study='hs1', condition='noise_high', start=start, seed=seed,
                                 scenario=scenario, method=method))
    # H4 rerun with the approved larger probe policy (probe_policy_v2); the passive
    # reference is 'full' from the main and robustness studies (same jobs).
    for (split, start), seed in product(development, (2022, 2023)):
        for scenario in ALL_SCENARIOS:
            jobs.append(dict(base, study='h4', start=start, seed=seed, scenario=scenario, method='full_active'))
        for scenario in ROBUST_SCENARIOS:
            jobs.append(dict(base, study='h4', condition='noise_high', start=start, seed=seed, scenario=scenario,
                             method='full_active'))
    # Multi-building study (researcher decisions 2026-12-02): the main design on
    # every additional DEVELOPMENT house of building_set_v1 (per-house calibration);
    # held-out test houses are never planned here.
    houses = json.loads((ROOT / 'configs/simulation/building_set_v1.json').read_text())['houses']
    for entry in houses:
        if entry['role'] != 'development' or entry['building'].endswith('102040'):
            continue
        for (split, start), seed in product(development, (2022, 2023)):
            for scenario in ALL_SCENARIOS:
                for method in V2_METHODS:
                    jobs.append(dict(base, study='houses', building=entry['building'], climate=entry['climate'],
                                     start=start, seed=seed, scenario=scenario, method=method))
    # Common already-violating handover cohort (candidate construction, protocol
    # draft section 2); only episodes with a violating handover are run.
    for key, entry in sorted(HANDOVER.items()):
        start, seed, scenario = key
        for method in V2_METHODS:
            jobs.append(dict(base, study='handover', start=start, seed=seed, scenario=scenario, method=method))
    # Approved primary cohort v2 (comfort + EV-progress triggers) with the
    # adaptive-model baseline added (researcher decisions 2026-12-03).
    for key, entry in sorted(HANDOVER_V2.items()):
        start, seed, scenario = key
        for method in V2_METHODS + ('adaptive_model',):
            jobs.append(dict(base, study='handover_v2', start=start, seed=seed, scenario=scenario, method=method))
    # Adaptive-model baseline on the main (clean) and high-noise designs; its
    # comparators come from the main and robustness studies (same jobs).
    for (split, start), seed in product(development, (2022, 2023)):
        for scenario in ALL_SCENARIOS:
            jobs.append(dict(base, study='adaptive', start=start, seed=seed, scenario=scenario,
                             method='adaptive_model'))
        for scenario in ROBUST_SCENARIOS:
            jobs.append(dict(base, study='adaptive', condition='noise_high', start=start, seed=seed,
                             scenario=scenario, method='adaptive_model'))
    for job in jobs:
        job['id'] = sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()[:20]
    return jobs


def plan():
    """Campaign v1 (kept for reproducibility of campaign_v1_runs.jsonl.gz)."""
    jobs = []
    evaluation = windows(('calibration', 'development'), V1_SPLIT)
    for split, start in evaluation:
        for scenario in ALL_SCENARIOS:
            for method in MAIN_METHODS:
                jobs.append(dict(study='main', split=split, start=start, seed=2022, scenario=scenario,
                                 method=method, tariff='tou', onset_step=16))
    development = windows(('development',), V1_SPLIT)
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


HANDOVER_PATH = ROOT / 'configs/simulation/handover_cohort_candidate_v1.json'
HANDOVER_VERSION = 'handover_cohort_candidate_v1'
HANDOVER = ({(e['start'], e['seed'], e['scenario']): e
             for e in json.loads(HANDOVER_PATH.read_text())['entries'] if e['status'] == 'violating_handover'}
            if HANDOVER_PATH.exists() else {})
# Approved primary cohort (2026-12-03): comfort + EV-progress triggers.
HANDOVER_V2_PATH = ROOT / 'configs/simulation/handover_cohort_v2.json'
HANDOVER_V2_VERSION = 'handover_cohort_v2'
HANDOVER_V2 = ({(e['start'], e['seed'], e['scenario']): e
                for e in json.loads(HANDOVER_V2_PATH.read_text())['entries'] if e['status'] == 'violating_handover'}
               if HANDOVER_V2_PATH.exists() else {})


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
                              model_events=len(decision.get('model_events') or []),
                              plan_step=decision.get('plan_step'), plan_stopped=decision.get('plan_stopped'),
                              plan_issued=(decision.get('plan_issued') or {}).get('steps'),
                              probe=((decision.get('probe') or {}).get('device')
                                     if (decision.get('probe') or {}).get('status') == 'probe' else None)))
    metrics = {k: v for k, v in run['metrics'].items() if not isinstance(v, (list, dict))}
    return dict(metrics=metrics, rows=rows, decisions=decisions, contract=run['contract'],
                workflow_version=run.get('intervention_config'), plan_stats=run.get('plan_stats'),
                probes_used=run.get('probes_used'), probe_magnitudes=run.get('probe_magnitudes'),
                building=run.get('building'), climate=run.get('climate'),
                contract_history=run['contract_history'], evaluator=run['evaluator'])


def execute(job):
    from hems_sim.experiments.home_runtime import run_home
    method = job['method']
    options = dict(split=job['split'], start=job['start'], seed=job['seed'], scenario=job['scenario'],
                   transitions=32, tariff=job['tariff'], onset_step=job['onset_step'])
    if 'ev_profile' in job:
        options['ev_profile'] = job['ev_profile']
        options.update(NOISE.get(AWARE.get(job.get('condition'), job.get('condition')), {}))
        if job.get('condition') in AWARE:
            policy = json.loads((ROOT / f"configs/simulation/scm_policy_{AWARE[job['condition']]}.json").read_text())
            options['workflow'] = {'scm_policy': {k: policy[k] for k in ('scale_multiplier', 'unknown_log_weight',
                                                                          'minimum_probability', 'minimum_margin')}}
        if job.get('building'):
            options['building'] = job['building']
        if job.get('condition') == 'no_lookahead':
            options['workflow'] = {'tariff_lookahead': False}
        if job.get('study') == 'h4':
            options['probe_magnitudes'] = json.loads(
                (ROOT / 'configs/simulation/probe_policy_v2.json').read_text())['maximum_normalized_command_change']
        if job.get('study') in ('handover', 'handover_v2'):
            cohort, version = ((HANDOVER, HANDOVER_VERSION) if job['study'] == 'handover'
                               else (HANDOVER_V2, HANDOVER_V2_VERSION))
            entry = cohort[(job['start'], job['seed'], job['scenario'])]
            options['handover'] = dict(step=entry['step'], actions=entry['actions'],
                                       state_digest=entry['state_digest'], source=version)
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
    parser.add_argument('--campaign', default='campaign_v2')
    parser.add_argument('--studies', default='main,seed,onset,tariff')
    parser.add_argument('--plan', choices=('v1', 'v2'), default='v2')
    parser.add_argument('--calibrated-only', action='store_true',
                        help='houses study: only houses whose per-house calibration exists')
    args = parser.parse_args()
    output = ROOT / 'outputs/campaign' / args.campaign
    output.mkdir(parents=True, exist_ok=True)
    studies = set(args.studies.split(','))
    if args.plan == 'v2' and args.studies == 'main,seed,onset,tariff':
        studies = {'main', 'robustness', 'onset', 'tariff', 'sensor_aware'}
    jobs = [job for job in (plan_v2() if args.plan == 'v2' else plan()) if job['study'] in studies and not (output / f"{job['id']}.json").exists()]
    if args.calibrated_only:
        jobs = [job for job in jobs if not job.get('building') or
                (ROOT / 'configs/simulation/buildings' / f"{job['building']}.calibration.json").exists()]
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
