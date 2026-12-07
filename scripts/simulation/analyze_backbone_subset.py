"""P8.11 amendment 1 analysis: Claude + Gemini vs gpt-6-luna on the 16-episode subset.

Same scoring, estimator and decision rule as the frozen analyze_backbone_heldout.py (verified recovery
W = 3 h, eps_T = 0 on oracle-recoverable episodes; failed runs not restored; paired window-cluster
bootstrap, 10,000 resamples, seed 20261207; non-inferiority at -5 points, Holm over the amendment's
contrasts at alpha 0.05), restricted to the amendment's episodes and backbones.
Descriptive only (no verdict): Qwen and DeepSeek runs that exist from the interrupted 64-episode run,
paired with gpt-6-luna on the episodes they completed.

    python scripts/simulation/analyze_backbone_subset.py
Writes reports/experiments/backbone_subset16.json and .csv
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_backbone_heldout import JEV, MARGIN, OUT, REFERENCE_BACKBONE, SEED, ALPHA, slug  # noqa: E402
from analyze_jev_heldout import cluster_bootstrap  # noqa: E402
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, add_cohorts, run_record  # noqa: E402
from summarize_live_jev import usage  # noqa: E402

AMENDMENT = ROOT / 'configs/simulation/backbone_amendment1.json'
REPORT = ROOT / 'reports/experiments/backbone_subset16.json'
PARTIAL = ('gapgpt-qwen-3.6', 'gapgpt-deepseek-v4.1-flash')


def records_for(entries, backbones):
    cohort = {('clean', None, e['start'], e['seed'], e['scenario']): e for e in entries}
    base = dict(study='handover_v3', split='test', method='full', tariff='tou', onset_step=16, condition='clean',
                variant='', building=REFERENCE)
    folders = {b: (JEV / 'llm_only' if b == REFERENCE_BACKBONE else OUT / slug(b)) for b in backbones}
    records, missing = [], []
    for entry in entries:
        name = f"{entry['start']}-{entry['seed']}-{entry['scenario']}"
        keys = dict(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'])
        raw = json.loads((JEV / 'oracle' / f'{name}.json').read_text(encoding='utf-8'))
        records.append(dict(run_record(dict(compact(raw), **dict(base, method='oracle_witness'), **keys,
                                            status='completed'), cohort), arm='oracle'))
        for backbone, folder in folders.items():
            path, failed = folder / f'{name}.json', folder / f'{name}.failed.json'
            if path.exists():
                raw = json.loads(path.read_text(encoding='utf-8'))
                record = run_record(dict(compact(raw), **base, **keys, status='completed'), cohort)
                record.update(usage(raw, ()))
            elif failed.exists():
                record = run_record(dict(base, **keys, status='failed',
                                         error=json.loads(failed.read_text())['error']), cohort)
            else:
                missing.append((backbone, name))
                continue
            records.append(dict(record, arm=backbone))
    frame = add_cohorts(pd.DataFrame(records))
    return frame[frame.arm != 'oracle'], missing


def arm_summary(frame):
    out = {}
    for arm, group in frame.groupby('arm'):
        rec = group[group.cohort == 'reactive, recoverable']
        out[arm] = dict(runs=len(group), failed=int((group.status != 'completed').sum()), recoverable=len(rec),
                        verified_recovery=float(rec.restored.mean()) if len(rec) else None,
                        comfort_dh=float(group.comfort_dh.mean()), cost=float(group.cost.mean()),
                        llm_calls=float(group.llm_calls.mean()), llm_tokens=float(group.llm_tokens.mean()),
                        provider_seconds=float(group.provider_seconds.mean()),
                        invalid_replies_per_episode=float(group.invalid.mean()))
    return out


def paired_contrast(frame, backbone, rng):
    rec = frame[frame.cohort == 'reactive, recoverable']
    pivot = rec.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored')
    paired = (pivot[backbone] - pivot[REFERENCE_BACKBONE]).dropna().rename('diff').reset_index()
    boots = cluster_bootstrap(paired, rng)
    return dict(pairs=len(paired), windows=int(paired.start.nunique()), estimate=float(paired['diff'].mean()),
                ci95_window_cluster=[float(q) for q in np.quantile(boots, [.025, .975])],
                p_inferior=float(np.mean(boots <= MARGIN)))


def main():
    amendment = json.loads(AMENDMENT.read_text(encoding='utf-8'))
    all_entries = json.loads((JEV / 'cohort.json').read_text())['entries']
    by_name = {f"{e['start']}-{e['seed']}-{e['scenario']}": e for e in all_entries}
    entries = [by_name[n] for n in amendment['episodes']]
    backbones = [REFERENCE_BACKBONE] + amendment['run_backbones']
    frame, missing = records_for(entries, backbones)
    frame.to_csv(REPORT.with_suffix('.csv'), index=False)
    summary = dict(amendment_id=amendment['amendment_id'], reference=REFERENCE_BACKBONE,
                   margin_points=MARGIN * 100, episodes=len(entries), missing_runs=len(missing),
                   arms=arm_summary(frame), contrasts={}, verdict=None)
    if missing:
        summary.update(verdict='incomplete', missing=missing)
    else:
        rng = np.random.default_rng(SEED)
        for backbone in amendment['run_backbones']:
            summary['contrasts'][backbone] = paired_contrast(frame, backbone, rng)
        order = sorted(summary['contrasts'], key=lambda b: summary['contrasts'][b]['p_inferior'])
        stop = False
        for rank, backbone in enumerate(order):
            c = summary['contrasts'][backbone]
            c['holm_threshold'] = ALPHA / (len(order) - rank)
            stop = stop or c['p_inferior'] > c['holm_threshold']
            c['non_inferior_holm'] = not stop
        robust = all(c['non_inferior_holm'] for c in summary['contrasts'].values())
        summary['verdict'] = 'robust to the backbone' if robust else 'not shown robust to the backbone'
    # Descriptive: interrupted Qwen / DeepSeek runs, on the episodes each completed (any of the 64).
    partial = {}
    for backbone in PARTIAL:
        done = [e for e in all_entries
                if (OUT / slug(backbone) / f"{e['start']}-{e['seed']}-{e['scenario']}.json").exists()]
        if not done:
            continue
        pframe, _ = records_for(done, [REFERENCE_BACKBONE, backbone])
        rec = pframe[pframe.cohort == 'reactive, recoverable']
        pivot = rec.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored').dropna()
        partial[backbone] = dict(episodes=len(done), arms=arm_summary(pframe),
                                 paired_recoverable=len(pivot),
                                 difference=float((pivot[backbone] - pivot[REFERENCE_BACKBONE]).mean())
                                 if len(pivot) else None, note='descriptive; not part of the decision rule')
    summary['partial_descriptive'] = partial
    REPORT.write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
