"""Development evaluation of the D2 abstention fix (2026-12-06): d2_abstention='replan'.

Re-runs the stored campaign_v3 'full' runs of the D2 ablation (variant 'd2', reference house,
episodes labelled 'reactive, recoverable') with run_home(d2_abstention='replan'), everything else
identical, and compares verified recovery (frozen scorer, eps_T = 0) with the stored 'd2' run
(original policy: an unusable diagnosis sends the hour to the deterministic fallback) and with the
stored 'full' run without D2. Development windows only. Runs are cached and resumed.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\tune_d2_policy.py --workers 8
Writes reports/experiments/d2_policy_dev.json
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import functools
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
STORE = ROOT / 'outputs/campaign/campaign_v3'
CACHE = ROOT / 'outputs/d2_policy/replan'
RESAMPLES, SEED = 4000, 20261206


def episodes():
    frame = pd.read_csv(ROOT / 'reports/experiments/campaign_v3_runs.csv.gz', low_memory=False)
    frame['condition'] = frame['condition'].fillna('clean')
    frame['building'] = frame['building'].fillna(REFERENCE)
    frame['variant'] = frame['variant'].fillna('')
    return frame[(frame.method == 'full') & (frame.building == REFERENCE) & (frame.cohort == 'reactive, recoverable')]


def run_one(item):
    import hems_sim.experiments.home_runtime as runtime
    import run_campaign as rc
    from summarize_campaign import scored_episode, scorer_parameters
    from hems_sim.evaluation.scorer import verified_recovery
    run_id, out_path = item
    if os.path.exists(out_path):
        return json.loads(open(out_path, encoding='utf-8').read())
    stored = json.loads((STORE / f'{run_id}.json').read_text(encoding='utf-8'))
    job = {k: stored[k] for k in ('study', 'split', 'start', 'seed', 'scenario', 'method', 'tariff', 'onset_step',
                                  'condition', 'variant', 'building', 'ev_profile', 'topology', 'decision_points')
           if k in stored and stored[k] is not None}
    if job.get('building') == REFERENCE:
        job.pop('building')
    original = runtime.run_home
    runtime.run_home = functools.partial(original, d2_abstention='replan')
    try:
        result = rc.execute(job)
    finally:
        runtime.run_home = original
    row = dict(id=run_id, status=result['status'], error=result.get('error'))
    if result['status'] == 'completed':
        row.update(restored=float(verified_recovery(scored_episode(result), scorer_parameters(result))),
                   comfort_dh=sum(r['comfort'] for r in result['rows'] if r['scored']),
                   fallback_hours=sum(1 for d in result['decisions'] if d.get('fallback')))
    with open(out_path, 'w', encoding='utf-8') as handle:
        handle.write(json.dumps(row) + '\n')
    return row


def cluster_ci(frame, column, rng):
    if frame.empty:
        return None
    groups = [g.to_numpy() for _, g in frame.groupby('start')[column]]
    boots = [np.concatenate([groups[j][rng.integers(len(groups[j]), size=len(groups[j]))]
                             for j in rng.integers(len(groups), size=len(groups))]).mean() for _ in range(RESAMPLES)]
    return [float(q) for q in np.quantile(boots, [.025, .975])]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    frame = episodes()
    d2 = frame[frame.variant == 'd2']
    CACHE.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = pd.DataFrame(list(pool.map(run_one, [(rid, str(CACHE / f'{rid}.json')) for rid in d2.id], chunksize=4)))
    keys = ['study', 'condition', 'start', 'seed', 'scenario', 'onset_step']
    merged = rows.merge(d2[['id'] + keys + ['restored']].rename(columns={'restored': 'restored_d2'}), on='id')
    # The ablation studies reuse the plain 'full' runs of their parent studies.
    parent = {'ablation': ('main', 'realistic'), 'ablation_handover': ('handover_v3',),
              'ablation_robustness': ('robustness',)}
    plain = frame[frame.variant == ''].copy()
    plain = pd.concat([plain[plain.study.isin(parents)].assign(study=child) for child, parents in parent.items()])
    plain = plain.drop_duplicates(keys)[keys + ['restored']].rename(columns={'restored': 'restored_full'})
    merged = merged.merge(plain, on=keys, how='left')
    merged['restored'] = merged.restored.fillna(0)
    merged['diff_vs_d2'] = merged.restored - merged.restored_d2
    merged['diff_vs_full'] = merged.restored - merged.restored_full
    rng = np.random.default_rng(SEED)
    report = {}
    for (study, condition), group in merged.groupby(['study', 'condition']):
        report[f'{study}/{condition}'] = dict(
            episodes=len(group), failed=int((group.status != 'completed').sum()),
            recovery_d2_original=float(group.restored_d2.mean()), recovery_d2_replan=float(group.restored.mean()),
            recovery_full_without_d2=float(group.restored_full.mean()),
            replan_minus_original=float(group.diff_vs_d2.mean()), ci95_vs_original=cluster_ci(group, 'diff_vs_d2', rng),
            replan_minus_full=float(group.diff_vs_full.mean()),
            ci95_vs_full=cluster_ci(group.dropna(subset=['diff_vs_full']), 'diff_vs_full', rng))
    out = ROOT / 'reports/experiments/d2_policy_dev.json'
    out.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
