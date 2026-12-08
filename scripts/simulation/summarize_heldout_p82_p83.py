"""Held-out descriptive tables for P8.2 (diagnosis) and P8.3 (cause structure), researcher decision 2026-12-08.

Computed from the EXISTING held-out runs of the confirmatory test (protocol_freeze_v1; 8 test windows, seeds
2022/2023, reference house + 3 test houses); no simulation is rerun. These are descriptive tables, not new
hypotheses: the confirmatory family stays H1-H4 (heldout_v1_confirmatory.json).

P8.2 (hour-level, after onset; same definitions as notebook II.7 on development data):
  coverage            share of representable hours with an emitted cause
  accuracy_when_emitted, accuracy_all_hours, correct_or_withheld (credits withholding for out-of-catalogue faults)
  false_alarm_rate    on healthy episodes
  ece, brier_top      calibration of the top-hypothesis probability (10 equal bins; Brier of the top hypothesis)
P8.3 (episode-level, oracle-recoverable reactive episodes): verified recovery by scenario family for the main
  methods, and full minus diagnosis-free per family with a 95% cluster-bootstrap interval (clusters = house x
  window, episodes nested; 10,000 resamples, seed 20261208).

    python scripts/simulation/summarize_heldout_p82_p83.py
Writes reports/experiments/heldout_p82_p83.json
"""
import json

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

DATA = ROOT / 'reports/experiments'
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
DIAGNOSERS = ['full', 'full_robust', 'full_active', 'rule_diagnosis', 'bayesian_diagnosis', 'dbn_diagnosis',
              'eecl_diagnosis', 'agentic_fdd_diagnosis']
METHODS = ['full', 'full_robust', 'diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'optimizer_only']
FAMILIES = ['equipment, catalogue', 'equipment, off-catalogue severity', 'simultaneous, catalogue',
            'cascading, catalogue', 'intermittent, catalogue', 'forecast error']
RESAMPLES, SEED = 10_000, 20261208


def ece(prob, correct, bins=10):
    prob, correct = np.asarray(prob, float), np.asarray(correct, float)
    index = np.clip((prob * bins).astype(int), 0, bins - 1)
    return float(sum(abs(prob[index == b].mean() - correct[index == b].mean()) * (index == b).mean()
                     for b in range(bins) if (index == b).any()))


def diagnosis_scores(d):
    rep = d[d.representable]
    emitted = rep[rep.emitted]
    healthy = d[d.scenario == 'healthy']
    probs = d[d.top_prob.notna()]
    return dict(hours=int(len(d)), coverage=float(rep.emitted.mean()),
                accuracy_when_emitted=float(emitted.correct.mean()) if len(emitted) else None,
                accuracy_all_hours=float(rep.correct.mean()), correct_or_withheld=float(d.correct_or_withheld.mean()),
                false_alarm_rate=float(healthy.false_alarm.mean()) if len(healthy) else None,
                ece=ece(probs.top_prob, probs.top_correct) if len(probs) else None,
                brier_top=float(((probs.top_prob - probs.top_correct) ** 2).mean()) if len(probs) else None)


def cluster_interval(diffs, rng):
    groups = [g['diff'].to_numpy() for _, g in diffs.groupby(['building', 'start'])]
    draws = np.empty(RESAMPLES)
    for i in range(RESAMPLES):
        picked = rng.integers(len(groups), size=len(groups))
        draws[i] = np.concatenate([groups[j][rng.integers(len(groups[j]), size=len(groups[j]))] for j in picked]).mean()
    return [float(q) for q in np.quantile(draws, [.025, .975])]


def main():
    out = dict(source='heldout_v1 (protocol_freeze_v1), existing runs; descriptive', p82={}, p83={})
    diag = pd.read_csv(DATA / 'heldout_v1_diagnosis.csv.gz', low_memory=False)
    diag = diag[diag.variant.isna() & diag.method.isin(DIAGNOSERS)]
    for houses, part in (('reference house', diag[diag.building == REFERENCE]), ('all four houses', diag)):
        for condition, group in part.groupby('condition'):
            out['p82'][f'{houses} / {condition}'] = {m: diagnosis_scores(g) for m, g in group.groupby('method')}
    runs = pd.read_csv(DATA / 'heldout_v1_runs.csv.gz', low_memory=False)
    runs = runs[runs.variant.isna() & (runs.cohort == 'reactive, recoverable') & runs.method.isin(METHODS)]
    rng = np.random.default_rng(SEED)
    for (study, condition), part in runs.groupby(['study', 'condition']):
        table = {}
        for family in FAMILIES:
            fam = part[part.family == family]
            if fam.empty:
                continue
            row = {m: float(g.restored.mean()) for m, g in fam.groupby('method')}
            row['episodes'] = int(fam[fam.method == 'full'].shape[0])
            keys = ['building', 'start', 'seed', 'scenario']
            pivot = fam.pivot_table(index=keys, columns='method', values='restored').dropna(subset=['full', 'diagnosis_free'])
            diffs = (pivot['full'] - pivot['diagnosis_free']).rename('diff').reset_index()
            if len(diffs):
                row['full_minus_diagnosis_free'] = float(diffs['diff'].mean())
                row['ci95'] = cluster_interval(diffs, rng)
            table[family] = row
        out['p83'][f'{study} / {condition}'] = table
    (DATA / 'heldout_p82_p83.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    for key, table in out['p83'].items():
        print(key)
        print(pd.DataFrame(table).T.round(3).to_string())
    for key, table in out['p82'].items():
        print(key)
        print(pd.DataFrame(table).T.round(3).to_string())


if __name__ == '__main__':
    main()
