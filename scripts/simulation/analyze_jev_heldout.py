"""P7.9 / H5 frozen analysis: the Jev combination (Jev at D1) vs LLM-only on fresh test seeds.

Frozen with configs/simulation/jev_freeze_v1.json before any held-out Jev run. Reads the runs of
run_jev_heldout.py and scores them as the campaign does (compact + run_record, verified recovery
with W = 3 h, eps_T = 0). Recoverability: the evaluator-only oracle witness on the same episode
(add_cohorts; 'reactive, recoverable').

H5 (supported iff both hold):
  * non-inferior recovery: the 2.5 % quantile of the paired recovery difference (jev_D1 minus
    llm_only) over recoverable episodes is above -5 points. Primary estimator: window-cluster
    bootstrap with episodes nested (resample the 8 windows, then episodes within each), 10,000
    resamples, seed 20261206. The episode bootstrap is reported as secondary;
  * lower inference cost: mean LLM tokens per episode lower in jev_D1 than in llm_only (all
    episodes). Jev tokens and calls are reported beside it, not priced.
Failed runs count as not restored. The analysis refuses to report a verdict while any sampled
episode lacks a completed or failed run in either arm.

    python scripts/simulation/analyze_jev_heldout.py
Writes reports/experiments/jev_heldout.json and .csv
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, add_cohorts, run_record  # noqa: E402
from summarize_live_jev import usage  # noqa: E402

OUT = ROOT / 'outputs/jev_heldout'
MARGIN = -.05
RESAMPLES, BOOT_SEED = 10000, 20261206
ARMS = {'llm_only': (), 'jev_D1': ('D1',)}


def cluster_bootstrap(frame, rng):
    """Paired difference by window cluster, episodes nested."""
    groups = [g.to_numpy() for _, g in frame.groupby('start')['diff']]
    out = np.empty(RESAMPLES)
    for i in range(RESAMPLES):
        picked = rng.integers(len(groups), size=len(groups))
        values = np.concatenate([groups[j][rng.integers(len(groups[j]), size=len(groups[j]))] for j in picked])
        out[i] = values.mean()
    return out


def main():
    cohort_file = json.loads((OUT / 'cohort.json').read_text())
    entries = cohort_file['entries']
    cohort = {('clean', None, e['start'], e['seed'], e['scenario']): e for e in entries}
    base = dict(study='handover_v3', split=cohort_file['split'], method='full', tariff='tou', onset_step=16, condition='clean',
                variant='', building=REFERENCE)
    records, missing = [], []
    for entry in entries:
        name = f"{entry['start']}-{entry['seed']}-{entry['scenario']}"
        keys = dict(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'])
        oracle = OUT / 'oracle' / f'{name}.json'
        raw = json.loads(oracle.read_text(encoding='utf-8'))
        records.append(dict(run_record(dict(compact(raw), **dict(base, method='oracle_witness'), **keys,
                                            status='completed'), cohort), arm='oracle'))
        for arm, points in ARMS.items():
            path, failed = OUT / arm / f'{name}.json', OUT / arm / f'{name}.failed.json'
            if path.exists():
                raw = json.loads(path.read_text(encoding='utf-8'))
                record = run_record(dict(compact(raw), **base, **keys, status='completed'), cohort)
                record.update(usage(raw, points))
            elif failed.exists():
                record = run_record(dict(base, **keys, status='failed',
                                         error=json.loads(failed.read_text())['error']), cohort)
            else:
                missing.append((arm, name))
                continue
            records.append(dict(record, arm=arm))
    frame = add_cohorts(pd.DataFrame(records))
    frame = frame[frame.arm != 'oracle']
    frame.to_csv(ROOT / 'reports/experiments/jev_heldout.csv', index=False)
    summary = dict(freeze_id=cohort_file['freeze_id'], margin_points=MARGIN * 100, episodes=len(entries),
                   missing_runs=len(missing), arms={}, h5=None)
    for arm, group in frame.groupby('arm'):
        rec = group[group.cohort == 'reactive, recoverable']
        summary['arms'][arm] = dict(
            runs=len(group), failed=int((group.status != 'completed').sum()), recoverable=len(rec),
            verified_recovery=float(rec.restored.mean()), comfort_dh=float(group.comfort_dh.mean()),
            cost=float(group.cost.mean()), llm_calls=float(group.llm_calls.mean()),
            llm_tokens=float(group.llm_tokens.mean()), jev_calls=float(group.jev_calls.mean()),
            jev_tokens=float(group.jev_tokens.mean()), provider_seconds=float(group.provider_seconds.mean()))
    if missing:
        summary['h5'] = dict(verdict='incomplete', missing=missing[:20])
    else:
        rec = frame[frame.cohort == 'reactive, recoverable']
        pivot = rec.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored').dropna()
        paired = (pivot['jev_D1'] - pivot['llm_only']).rename('diff').reset_index()
        rng = np.random.default_rng(BOOT_SEED)
        cluster = cluster_bootstrap(paired, rng)
        episode = np.array([rng.choice(paired['diff'].to_numpy(), len(paired)).mean() for _ in range(RESAMPLES)])
        tokens = {arm: summary['arms'][arm]['llm_tokens'] for arm in ARMS}
        non_inferior = bool(np.quantile(cluster, .025) > MARGIN)
        cheaper = bool(tokens['jev_D1'] < tokens['llm_only'])
        summary['h5'] = dict(
            pairs=len(paired), windows=int(paired.start.nunique()), estimate=float(paired['diff'].mean()),
            ci95_window_cluster=[float(q) for q in np.quantile(cluster, [.025, .975])],
            ci95_episode=[float(q) for q in np.quantile(episode, [.025, .975])],
            non_inferior_recovery=non_inferior,
            llm_tokens_saved_per_episode=float(tokens['llm_only'] - tokens['jev_D1']), lower_llm_cost=cheaper,
            verdict='supported' if non_inferior and cheaper else 'not supported')
    (ROOT / 'reports/experiments/jev_heldout.json').write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
