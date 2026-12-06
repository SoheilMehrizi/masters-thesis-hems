"""P8.11 frozen analysis: fixed-workflow backbones on the 64 held-out episodes (backbone_freeze_v1).

Arms: gpt-6-luna (reference; the Jev test's LLM-only arm, reused) and every other backbone run by
run_backbone_heldout.py. Runs are scored as the campaign scores them (compact + run_record,
verified recovery W = 3 h, eps_T = 0); recoverability from the Jev test's oracle-witness runs of
the same episodes. Failed runs count as not restored.

Per backbone: verified recovery on recoverable episodes, comfort, cost, LLM calls, tokens, provider
seconds, invalid replies (workflow events not 'chosen', i.e. answered by the safe fallback).
Contrasts (frozen): each backbone minus gpt-6-luna, paired over recoverable episodes, window-cluster
bootstrap (episodes nested, 10,000 resamples, seed 20261207). Non-inferiority at -5 points, one-sided:
p = share of bootstrap means <= -0.05; Holm over the backbone contrasts at family alpha 0.05.
"Workflow robust to the backbone" iff every contrast is non-inferior after Holm.
No verdict while any episode lacks a run in any arm.

    python scripts/simulation/analyze_backbone_heldout.py
Writes reports/experiments/backbone_heldout.json and .csv
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_jev_heldout import cluster_bootstrap  # noqa: E402  (same estimator as the Jev test)
from run_campaign import compact  # noqa: E402
from summarize_campaign import REFERENCE, add_cohorts, run_record  # noqa: E402
from summarize_live_jev import usage  # noqa: E402

JEV = ROOT / 'outputs/jev_heldout'
OUT = ROOT / 'outputs/backbone_heldout'
REFERENCE_BACKBONE = 'gpt-6-luna'
MARGIN, SEED, ALPHA = -.05, 20261207, .05


def slug(model):
    return ''.join(c if c.isalnum() else '-' for c in model)


def main():
    freeze = json.loads((ROOT / 'configs/simulation/backbone_freeze_v1.json').read_text())
    backbones = [REFERENCE_BACKBONE] + freeze['design']['run_backbones']
    cohort_file = json.loads((JEV / 'cohort.json').read_text())
    entries = cohort_file['entries']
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
    frame = frame[frame.arm != 'oracle']
    frame.to_csv(ROOT / 'reports/experiments/backbone_heldout.csv', index=False)
    summary = dict(freeze_id=freeze['freeze_id'], reference=REFERENCE_BACKBONE, margin_points=MARGIN * 100,
                   episodes=len(entries), missing_runs=len(missing), arms={}, contrasts={}, verdict=None)
    for arm, group in frame.groupby('arm'):
        rec = group[group.cohort == 'reactive, recoverable']
        summary['arms'][arm] = dict(
            runs=len(group), failed=int((group.status != 'completed').sum()), recoverable=len(rec),
            verified_recovery=float(rec.restored.mean()), comfort_dh=float(group.comfort_dh.mean()),
            cost=float(group.cost.mean()), llm_calls=float(group.llm_calls.mean()),
            llm_tokens=float(group.llm_tokens.mean()), provider_seconds=float(group.provider_seconds.mean()),
            invalid_replies_per_episode=float(group.invalid.mean()))
    if missing:
        summary['verdict'] = 'incomplete'
        summary['missing'] = missing[:20]
    else:
        rec = frame[frame.cohort == 'reactive, recoverable']
        pivot = rec.pivot_table(index=['start', 'seed', 'scenario'], columns='arm', values='restored')
        rng = np.random.default_rng(SEED)
        for backbone in freeze['design']['run_backbones']:
            paired = (pivot[backbone] - pivot[REFERENCE_BACKBONE]).dropna().rename('diff').reset_index()
            boots = cluster_bootstrap(paired, rng)
            summary['contrasts'][backbone] = dict(
                pairs=len(paired), estimate=float(paired['diff'].mean()),
                ci95_window_cluster=[float(q) for q in np.quantile(boots, [.025, .975])],
                p_inferior=float(np.mean(boots <= MARGIN)))
        order = sorted(summary['contrasts'], key=lambda b: summary['contrasts'][b]['p_inferior'])
        stop = False
        for rank, backbone in enumerate(order):
            c = summary['contrasts'][backbone]
            c['holm_threshold'] = ALPHA / (len(order) - rank)
            stop = stop or c['p_inferior'] > c['holm_threshold']
            c['non_inferior_holm'] = not stop
        robust = all(c['non_inferior_holm'] for c in summary['contrasts'].values())
        summary['verdict'] = 'robust to the backbone' if robust else 'not shown robust to the backbone'
    (ROOT / 'reports/experiments/backbone_heldout.json').write_text(json.dumps(summary, indent=1) + '\n',
                                                                    encoding='utf-8')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
