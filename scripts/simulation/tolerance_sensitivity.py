"""Sensitivity of verified recovery to the comfort status tolerance eps_T (post-hoc, 2026-12-06).

The frozen endpoint (METRICS_PROTOCOL v1.0, protocol_freeze_v1) uses eps_T = 0.0 degC: an hour
counts as holding the comfort requirement only if the true temperature never leaves the
[low, high] band. Under the realistic condition the indoor temperature oscillates around the
1 degC band, and some episodes fail verification by a few thousandths of a degree.

This script re-scores the stored runs with eps_T in TOLERANCES (an hour holds if its
out-of-band excursion is <= eps_T degC). Recoverability is re-labelled with the same eps_T from
the oracle witness, so cohort and endpoint stay consistent. The frozen eps_T = 0 result is the
confirmatory one; this is a disclosed secondary sensitivity analysis.

    python scripts/simulation/tolerance_sensitivity.py
Writes reports/experiments/tolerance_sensitivity.csv and .json.
"""
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys

import numpy as np
import pandas as pd

from hems_sim.evaluation.scorer import Episode, Interval, verified_recovery
from hems_sim.paths import ROOT

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from summarize_campaign import scored_episode, scorer_parameters  # noqa: E402

TOLERANCES = (0.0, 0.01, 0.05, 0.1, 0.2)
METHODS = ('full', 'full_robust', 'diagnosis_free', 'bayesian_diagnosis', 'rule_diagnosis', 'adaptive_model',
           'no_twin_ranking', 'full_active', 'oracle_witness')
STUDIES = ('handover_v3', 'realistic', 'main', 'robustness')
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
SOURCES = {'development': ('campaign_v3', 'outputs/campaign/campaign_v3'),
           'held-out': ('heldout_v1', 'outputs/campaign/heldout_v1')}


def rescore(item):
    path, keys = item
    run = json.loads(open(path, encoding='utf-8').read())
    out = dict(keys)
    if run['status'] != 'completed':
        out.update({f'r_{t}': 0 for t in TOLERANCES})
        return out
    base = scored_episode(run)  # frozen construction (eps_T = 0), reused for deadlines and status
    params = scorer_parameters(run)
    origin = (run.get('evaluator') or {}).get('handover_step') or run['onset_step']
    scored = [r for r in run['rows'] if r['scored'] and r['local'] >= origin]
    for t in TOLERANCES:
        # one-hour intervals: comfort degree-hours of the hour = its out-of-band excursion in degC
        intervals = tuple(Interval(r['local'] - origin, 1., r['comfort'] <= t + 1e-9) for r in scored)
        episode = Episode(intervals, base.deadlines, method_status=run['status'], original_contract_retained=True)
        out[f'r_{t}'] = verified_recovery(episode, params)
    return out


def main():
    items = []
    for label, (prefix, folder) in SOURCES.items():
        frame = pd.read_csv(ROOT / f'reports/experiments/{prefix}_runs.csv.gz', low_memory=False)
        frame['building'] = frame['building'].fillna(REFERENCE)
        frame['condition'] = frame['condition'].fillna('clean')
        frame = frame[frame.study.isin(STUDIES) & frame.method.isin(METHODS) & frame.family.ne('healthy')]
        for row in frame.itertuples(index=False):
            keys = dict(source=label, id=row.id, study=row.study, condition=row.condition, building=row.building,
                        window=row.window, seed=row.seed, scenario=row.scenario, family=row.family,
                        onset_step=row.onset_step, method=row.method, cohort_eps0=row.cohort)
            items.append((str(ROOT / folder / f'{row.id}.json'), keys))
    print(len(items), 'runs to re-score', flush=True)
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '8'))) as pool:
        rows = list(pool.map(rescore, items, chunksize=64))
    data = pd.DataFrame(rows)
    data.to_csv(ROOT / 'reports/experiments/tolerance_sensitivity.csv.gz', index=False, compression='gzip')
    keys = ['source', 'study', 'condition', 'building', 'window', 'seed', 'scenario', 'onset_step']
    reactive = data[data.cohort_eps0.isin(('reactive, recoverable', 'reactive, infeasible'))]
    summary = []
    for t in TOLERANCES:
        oracle = reactive[reactive.method == 'oracle_witness'].set_index(keys)[f'r_{t}'].rename('oracle')
        joined = reactive.join(oracle, on=keys)
        recoverable = joined[joined.oracle == 1]
        table = recoverable.groupby(['source', 'study', 'condition', 'method'])[f'r_{t}'].agg(['mean', 'size'])
        for (source, study, condition, method), (mean, size) in table.iterrows():
            summary.append(dict(eps_t=t, source=source, study=study, condition=condition, method=method,
                                recovery=float(mean), recoverable=int(size)))
    pd.DataFrame(summary).to_json(ROOT / 'reports/experiments/tolerance_sensitivity.json', orient='records', indent=1)
    print('done', flush=True)


if __name__ == '__main__':
    main()
