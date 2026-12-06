"""Ablation study completion (researcher request 2026-12-06), development data only.

The 2026-12-04 ablation study ran its nine arms on the onset cohort of the reference house
(clean and realistic) only. This script runs the same arms, plus the H-S1 arms
(full_lookahead, full_conditional), on the settings that were not covered:

* ablation_handover   - the primary handover cohort v3, reference house, clean + realistic;
* ablation_houses     - the handover cohort of the 9 other development houses, realistic;
* ablation_robustness - the onset cohort (ROBUST_SCENARIOS), reference house, under the four single
                        degradation conditions (low/high noise, device Twin mismatch, plant thermal
                        mismatch), with the rule-based reference these conditions lacked;
* hs1                 - the H-S1 arms on the realistic onset cohort, reference house.

References (full, full_robust, diagnosis_free, rule_based, oracle witness) already exist in
campaign_v3 for the same episodes. Results are written into outputs/campaign/campaign_v3 so they
share oracle labels and references; every run records its own code version.

run_campaign.py and summarize_campaign.py are frozen by protocol_freeze_v1, so this plan lives
here and reuses run_campaign.execute unchanged (handover arms run through the handover_v3 path).

    python scripts/simulation/run_ablation_v2.py --workers 14
    python scripts/simulation/run_ablation_v2.py --summarize
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
import run_campaign as rc  # noqa: E402

OUTPUT = ROOT / 'outputs/campaign/campaign_v3'
ARMS = rc.ABLATION_ARMS + (('full_lookahead', None), ('full_conditional', None))
SINGLE_CONDITIONS = ('noise_low', 'noise_high', 'twin_mismatch', 'thermal_mismatch_plant')
HANDOVER_STUDIES = ('ablation_handover', 'ablation_houses')


def plan():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    starts = set(split['physical_group_starts']['development'])
    base = dict(split='development', tariff='tou', onset_step=16, ev_profile='varied', condition='clean')
    jobs = []

    def add(study, method, variant, **fields):
        job = dict(base, study=study, method=method, **fields)
        if variant:
            job['variant'] = variant
        jobs.append(job)

    for key in sorted((k for k in rc.HANDOVER_V3 if k[2] in starts), key=lambda k: tuple(str(v) for v in k)):
        condition, building, start, seed, scenario = key
        if building is None:
            study = 'ablation_handover'
        elif condition == 'realistic':
            study = 'ablation_houses'
        else:
            continue
        for method, variant in ARMS:
            add(study, method, variant, condition=condition, start=start, seed=seed, scenario=scenario,
                **(dict(building=building) if building else {}))
    for start, seed in product(sorted(starts), (2022, 2023)):
        for condition in SINGLE_CONDITIONS:
            for scenario in rc.ROBUST_SCENARIOS:
                for method, variant in ARMS + (('rule_based', None),):
                    add('ablation_robustness', method, variant, condition=condition, start=start, seed=seed,
                        scenario=scenario)
        for scenario in rc.ALL_SCENARIOS:
            for method in ('full_lookahead', 'full_conditional'):
                add('hs1', method, None, condition='realistic', start=start, seed=seed, scenario=scenario)
    for job in jobs:
        job['id'] = sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()[:20]
    return jobs


def execute(job):
    """run_campaign.execute, routing the handover arms through the frozen handover_v3 path."""
    if job['study'] in HANDOVER_STUDIES:
        result = rc.execute(dict(job, study='handover_v3'))
        result['study'] = job['study']
        return result
    return rc.execute(job)


def oracle_source(row):
    """summarize_campaign.oracle_source extended to the gap-fill studies (same oracle episodes)."""
    if row['study'] in HANDOVER_STUDIES:
        return 'handover_v3'
    if row['study'] == 'ablation_robustness':
        return 'robustness'
    if row['study'] == 'hs1' and row['condition'] == 'realistic':
        return 'realistic'
    return ORIGINAL_ORACLE_SOURCE(row)


def summarize():
    """Re-summarize campaign_v3 (now including the gap-fill runs) with the extended oracle mapping."""
    global ORIGINAL_ORACLE_SOURCE
    import summarize_campaign as sc
    ORIGINAL_ORACLE_SOURCE = sc.oracle_source
    sc.oracle_source = oracle_source
    sys.argv = ['summarize_campaign.py', str(OUTPUT), str(ROOT / 'reports/experiments/campaign_v3')]
    sc.main()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--summarize', action='store_true')
    args = parser.parse_args()
    if args.summarize:
        summarize()
        return
    jobs = [job for job in plan() if not (OUTPUT / f"{job['id']}.json").exists()]
    print(f'{len(jobs)} runs to execute', flush=True)
    done = 0
    with ProcessPoolExecutor(args.workers) as pool:
        for future in as_completed([pool.submit(execute, job) for job in jobs]):
            result = future.result()
            (OUTPUT / f"{result['id']}.json").write_text(json.dumps(result, allow_nan=False), encoding='utf-8')
            done += 1
            if done % 200 == 0 or result['status'] != 'completed':
                print(done, result['study'], result['method'], result.get('variant'), result['scenario'],
                      result['status'], result.get('error', ''), flush=True)
    print('finished', done, flush=True)


if __name__ == '__main__':
    main()
