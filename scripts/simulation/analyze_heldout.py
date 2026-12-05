"""Frozen confirmatory analysis for the P8 held-out test (protocol_freeze_v1).

This file is listed in the freeze manifest: its SHA-256 is recorded before any test
window is executed, and the runtime refuses held-out runs if it changes afterwards.
It was dry-run on development data only (``--split development``) before the freeze.

Analysis plan (P8_PROTOCOL_DRAFT sections 2-4 and the researcher decisions of
2026-12-01 to 2026-12-04):

* Unit and cohort: the reactive, recoverable episodes (recoverability labelled by the
  evaluator-only oracle witness from the same state) of the neutral fixed-time handover
  cohort v3, confirmatory 'realistic' condition, reference house, 8 test windows x 2 seeds.
* Endpoint: verified recovery (P8.12 scorer; W = 3 h, cutoff = H - W, H = 18 h,
  EV tolerance 0.01 kWh). Failed runs stay in the denominator with recovery 0.
* Estimator: paired difference on identical episodes, cluster bootstrap over physical
  windows (seeds nested and resampled with their window), 10,000 resamples, fixed seed,
  percentile 95% interval; one-sided p = share of bootstrap means on the wrong side of 0.
* H1 (primary, alpha = 0.05 one-sided): full - diagnosis-free > 0.
* Secondary family, Holm at familywise alpha = 0.05: H2a full - rule diagnosis,
  H2b full - Bayesian diagnosis, H2c full - adaptive model, H3 full - no Twin ranking,
  H4 active - passive (full_active - full) on the probe-eligible cohort (passive run
  abstains or is confounded in at least one post-onset hour). Sample-size decision
  2026-12-01 option (a): H2b, H3 and H4 are expected to be underpowered at 8 windows and
  are interpreted mainly as estimates.
* Onset cohort (co-primary): the same H1 contrast on the onset cohort, realistic
  condition, reference house. Reported beside the handover result, not pooled with it.
* Generalisation (estimation only): H1 on the reference house plus the three held-out
  test houses (two-stage bootstrap: houses, then windows within house), per house,
  and the clean condition. Secondary endpoints (comfort degree-hours, cost, EV deadline
  met) for full vs diagnosis-free on every fault episode.

    python scripts/simulation/analyze_heldout.py reports/experiments/heldout_v1_runs.csv.gz \
        reports/experiments/heldout_v1_confirmatory --split test
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

REFERENCE = 'resstock-amy2018-2021-release-1-102040'
RESAMPLES = 10_000
BOOTSTRAP_SEED = 20261205
ALPHA = .05
KEYS = ['condition', 'building', 'window', 'seed', 'scenario', 'onset_step', 'tariff']
RECOVERABLE = 'reactive, recoverable'
FAULT_COHORTS = ('reactive, recoverable', 'reactive, infeasible', 'unknown cause')
SECONDARY = (('H2a', 'full', 'rule_diagnosis'), ('H2b', 'full', 'bayesian_diagnosis'),
             ('H2c', 'full', 'adaptive_model'), ('H3', 'full', 'no_twin_ranking'),
             ('H4', 'full_active', 'full'))


def paired(data, better, worse, metric):
    """Per-episode difference better - worse on identical episodes (hypothesis direction positive)."""
    a = data[data.method == better].drop_duplicates(KEYS).set_index(KEYS)[metric]
    b = data[data.method == worse].drop_duplicates(KEYS).set_index(KEYS)[metric]
    joined = pd.concat([a.rename('better'), b.rename('worse')], axis=1).dropna()
    joined['diff'] = joined['better'] - joined['worse']
    return joined.reset_index()


def bootstrap(diffs, seed=BOOTSTRAP_SEED):
    """Mean, 95% percentile interval and one-sided p (H: mean > 0); windows, or houses then windows."""
    if not len(diffs):
        return dict(n=0)
    rng = np.random.default_rng(seed)
    houses = {h: [g['diff'].to_numpy() for _, g in part.groupby('window')] for h, part in diffs.groupby('building')}
    names = list(houses)
    draws = np.empty(RESAMPLES)
    for r in range(RESAMPLES):
        chosen = names if len(names) == 1 else [names[i] for i in rng.integers(0, len(names), len(names))]
        values = []
        for h in chosen:
            groups = houses[h]
            values.extend(groups[i] for i in rng.integers(0, len(groups), len(groups)))
        draws[r] = np.concatenate(values).mean()
    low, high = np.percentile(draws, [2.5, 97.5])
    return dict(n=len(diffs), windows=int(diffs['window'].nunique()), houses=len(names),
                estimate=float(diffs['diff'].mean()), ci_low=float(low), ci_high=float(high),
                p_one_sided=float((draws <= 0).mean()),
                better=int((diffs['diff'] > 1e-9).sum()), worse=int((diffs['diff'] < -1e-9).sum()))


def holm(pvalues):
    order = np.argsort(pvalues)
    adjusted, running = np.empty(len(pvalues)), 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def contrast(data, better, worse, metric='verified_recovery', cohort=RECOVERABLE):
    sub = data[data.cohort == cohort] if cohort else data
    return bootstrap(paired(sub, better, worse, metric))


def analyse(frame):
    frame = frame.copy()
    frame['building'] = frame['building'].fillna(REFERENCE)
    frame['condition'] = frame['condition'].fillna('clean')
    handover = frame[frame.study == 'handover_v3']
    primary = handover[(handover.condition == 'realistic') & (handover.building == REFERENCE)]
    out = dict(cohort_counts={}, failures=dict(
        assigned=len(frame), not_completed=int((frame.status != 'completed').sum()),
        unassessed=int((frame.cohort == 'unassessed').sum())))
    for name, sub in (('handover_realistic_reference', primary),
                      ('onset_realistic_reference', frame[(frame.study == 'realistic') & (frame.building == REFERENCE)])):
        full = sub[sub.method == 'full']
        out['cohort_counts'][name] = {k: int(v) for k, v in full.cohort.value_counts().items()}
    h1 = contrast(primary, 'full', 'diagnosis_free')
    h1['supported'] = bool(h1.get('p_one_sided', 1.) < ALPHA)
    out['H1'] = h1
    family = []
    for name, better, worse in SECONDARY:
        data = primary
        if name == 'H4':
            passive = primary[primary.method == 'full']
            eligible = set(map(tuple, passive[passive.passive_gap == 1][KEYS].to_numpy().tolist()))
            data = primary[[tuple(k) in eligible for k in primary[KEYS].to_numpy().tolist()]]
        result = contrast(data, better, worse)
        result.update(hypothesis=name, contrast=f'{better} - {worse}' + (' (probe-eligible)' if name == 'H4' else ''))
        family.append(result)
    pvalues = np.array([r.get('p_one_sided', 1.) for r in family])
    for result, adjusted in zip(family, holm(pvalues)):
        result['p_holm'] = float(adjusted)
        result['supported'] = bool(adjusted < ALPHA)
    out['secondary_family'] = family
    onset = frame[(frame.study == 'realistic') & (frame.building == REFERENCE)]
    out['H1_onset_co_primary'] = contrast(onset, 'full', 'diagnosis_free')
    out['H1_onset_co_primary']['supported'] = bool(out['H1_onset_co_primary'].get('p_one_sided', 1.) < ALPHA)
    generalisation = dict(
        all_houses_realistic=contrast(handover[handover.condition == 'realistic'], 'full', 'diagnosis_free'),
        all_houses_clean=contrast(handover[handover.condition == 'clean'], 'full', 'diagnosis_free'),
        reference_clean=contrast(handover[(handover.condition == 'clean') & (handover.building == REFERENCE)],
                                 'full', 'diagnosis_free'),
        onset_all_houses_realistic=contrast(frame[frame.study == 'realistic'], 'full', 'diagnosis_free'),
        per_house_realistic={b: contrast(handover[(handover.condition == 'realistic') & (handover.building == b)],
                                         'full', 'diagnosis_free') for b in sorted(handover.building.unique())})
    out['generalisation'] = generalisation
    faults = primary[primary.cohort.isin(FAULT_COHORTS)]
    out['secondary_endpoints'] = {
        metric: contrast(faults, 'diagnosis_free', 'full', metric, cohort=None)  # positive = full lower
        for metric in ('comfort_dh', 'cost')}
    out['secondary_endpoints']['ev_deadline_met'] = contrast(faults, 'full', 'diagnosis_free', 'ev_deadline_met',
                                                             cohort=None)
    out['recovery_by_method'] = {
        m: float(primary[(primary.method == m) & (primary.cohort == RECOVERABLE)].verified_recovery.mean())
        for m in sorted(primary.method.unique())}
    return out


def markdown(result, split):
    def fmt(r):
        if not r.get('n'):
            return 'no pairs'
        return (f"{r['estimate']:+.3f} (95% CI {r['ci_low']:+.3f} to {r['ci_high']:+.3f}; n = {r['n']}, "
                f"{r['windows']} windows, {r['houses']} house{'s' if r['houses'] > 1 else ''})")
    h1 = result['H1']
    lines = [f'# Confirmatory analysis ({split} windows, protocol_freeze_v1)', '',
             f"Assigned runs {result['failures']['assigned']}, not completed {result['failures']['not_completed']}, "
             f"unassessed {result['failures']['unassessed']}.", '',
             '| Hypothesis | Estimate | p | Verdict |', '|---|---|---|---|',
             f"| H1 primary (handover, realistic, reference) | {fmt(h1)} | one-sided {h1.get('p_one_sided', float('nan')):.4f} | "
             f"{'supported' if h1['supported'] else 'not supported'} |"]
    for r in result['secondary_family']:
        lines.append(f"| {r['hypothesis']} {r['contrast']} | {fmt(r)} | Holm {r['p_holm']:.4f} | "
                     f"{'supported' if r['supported'] else 'not supported'} |")
    co = result['H1_onset_co_primary']
    lines.append(f"| H1 onset co-primary | {fmt(co)} | one-sided {co.get('p_one_sided', float('nan')):.4f} | "
                 f"{'supported' if co['supported'] else 'not supported'} |")
    lines += ['', '## Generalisation (estimation only)', '']
    for name, r in result['generalisation'].items():
        if name == 'per_house_realistic':
            for house, rr in r.items():
                lines.append(f'* {house} (realistic handover): {fmt(rr)}')
        else:
            lines.append(f'* {name}: {fmt(r)}')
    lines += ['', '## Secondary endpoints, full vs diagnosis-free (positive = full better)', '']
    lines += [f'* {k}: {fmt(v)}' for k, v in result['secondary_endpoints'].items()]
    lines += ['', '## Verified recovery by method (primary cohort)', '']
    lines += [f'* {k}: {v:.3f}' for k, v in result['recovery_by_method'].items()]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('runs', help='<prefix>_runs.csv.gz from summarize_campaign.py')
    parser.add_argument('output', help='output prefix (writes .json and .md)')
    parser.add_argument('--split', choices=('test', 'development'), default='test',
                        help="'development' is the pre-freeze dry run on development windows")
    args = parser.parse_args()
    frame = pd.read_csv(args.runs, low_memory=False)
    frame = frame[frame.split == args.split]
    if args.split == 'development':  # dry run: the development studies of the same design
        frame = frame[frame.study.isin(('handover_v3', 'realistic', 'main'))]
    result = analyse(frame)
    result.update(split=args.split, resamples=RESAMPLES, bootstrap_seed=BOOTSTRAP_SEED, alpha=ALPHA)
    Path(f'{args.output}.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    Path(f'{args.output}.md').write_text(markdown(result, args.split), encoding='utf-8')
    print(markdown(result, args.split))


if __name__ == '__main__':
    main()
