"""Frozen analysis of the held-out Kalman-filter test (filter_freeze_v1).

Scores every run as the campaign does (run_record, verified recovery W = 3 h, eps_T = 0; failed runs
not restored) and labels recoverability with the oracle witness of the same episode and condition
(summarize_campaign.add_cohorts, 'reactive, recoverable').

Primary (one-sided, alpha 0.025): realistic condition, full_filter minus full verified recovery over
recoverable episodes, paired; window-cluster bootstrap with episodes nested (10,000 resamples, seed
20261208). Supported iff the 2.5 % quantile is above 0.
Secondary (Holm over the three, alpha 0.05): non-inferiority of full_filter at -5 points under clean,
noise_low and noise_high (p = share of bootstrap means <= -0.05).
Exploratory (no decision): the full_filter_margin arm (filter + uncertainty margin) against full, per
condition; comfort degree-hours differences of both filter arms with intervals.

    python scripts/simulation/analyze_filter_heldout.py
Writes reports/experiments/filter_heldout.json and .csv.gz
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_jev_heldout import cluster_bootstrap  # noqa: E402
from summarize_campaign import add_cohorts, run_record  # noqa: E402

OUT = ROOT / 'outputs/filter_heldout'
FREEZE = ROOT / 'configs/simulation/filter_freeze_v1.json'
REPORT = ROOT / 'reports/experiments/filter_heldout.json'
PRIMARY, SECONDARY = 'realistic', ('clean', 'noise_low', 'noise_high')
ARM, EXPLORATORY = 'full_filter', 'full_filter_margin'
MARGIN, SEED, ALPHA = -.05, 20261208, .05
PARENT_STUDY = {'clean': 'main', 'realistic': 'realistic'}  # oracle-study convention of add_cohorts


def contrast(group, arm, rng):
    rec = group[group.cohort == 'reactive, recoverable']
    pivot = rec.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored').dropna()
    if not {'full', arm} <= set(pivot.columns) or pivot.empty:
        return dict(recoverable_pairs=0, p_below_margin=1., ci95=[None, None])
    paired = (pivot[arm] - pivot['full']).rename('diff').reset_index()
    comfort = group.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='comfort_dh').dropna()
    comfort = (comfort[arm] - comfort['full']).rename('diff').reset_index()
    boots, comfort_boots = cluster_bootstrap(paired, rng), cluster_bootstrap(comfort, rng)
    return dict(recoverable_pairs=len(paired), windows=int(paired.start.nunique()),
                recovery_full=float(pivot['full'].mean()), recovery_arm=float(pivot[arm].mean()),
                difference=float(paired['diff'].mean()), ci95=[float(q) for q in np.quantile(boots, [.025, .975])],
                p_below_margin=float(np.mean(boots <= MARGIN)), p_not_above_zero=float(np.mean(boots <= 0)),
                comfort_dh_full=float(group[group.arm == 'full'].comfort_dh.mean()),
                comfort_dh_difference=float(comfort['diff'].mean()),
                comfort_ci95=[float(q) for q in np.quantile(comfort_boots, [.025, .975])],
                changed_window_seeds={f'{s}/{d}': int(v) for (s, d), v in
                                      paired.groupby(['start', 'seed'])['diff'].sum().items() if v != 0})


def main():
    records = []
    for path in sorted(OUT.glob('*.json')):
        run = json.loads(path.read_text(encoding='utf-8'))
        run['study'] = PARENT_STUDY.get(run['condition'], 'robustness')
        record = run_record(run, {})
        record.update(arm=run['arm'])
        records.append(record)
    frame = add_cohorts(pd.DataFrame(records))
    frame = frame[frame.arm != 'oracle_witness']
    frame.to_csv(REPORT.with_suffix('.csv.gz'), index=False)
    rng = np.random.default_rng(SEED)
    summary = dict(freeze_id=json.loads(FREEZE.read_text())['freeze_id'], runs=len(records),
                   failed=int((frame.status != 'completed').sum()), conditions={}, exploratory={})
    for condition, group in frame.groupby('condition'):
        summary['conditions'][condition] = contrast(group, ARM, rng)
    for condition, group in frame.groupby('condition'):
        summary['exploratory'][condition] = contrast(group, EXPLORATORY, rng)
    primary = summary['conditions'][PRIMARY]
    summary['primary'] = dict(condition=PRIMARY, supported=bool(primary['ci95'][0] is not None
                                                                and primary['ci95'][0] > 0))
    order = sorted(SECONDARY, key=lambda c: summary['conditions'][c]['p_below_margin'])
    stop, secondary = False, {}
    for rank, condition in enumerate(order):
        threshold = ALPHA / (len(order) - rank)
        stop = stop or summary['conditions'][condition]['p_below_margin'] > threshold
        secondary[condition] = dict(holm_threshold=threshold, non_inferior=not stop)
    summary['secondary'] = secondary
    summary['verdict'] = ('adopt-ready: gain under the realistic condition, non-inferior elsewhere'
                          if summary['primary']['supported'] and all(v['non_inferior'] for v in secondary.values())
                          else 'realistic gain supported; not non-inferior everywhere'
                          if summary['primary']['supported'] else 'not supported')
    REPORT.write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
