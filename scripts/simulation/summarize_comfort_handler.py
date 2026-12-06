"""Development evidence for the noise-aware comfort handler: paired effects with window-cluster intervals.

Reads the cached handler runs of tune_comfort_handler.py (outputs/comfort_handler/<config>/) and the
stored campaign 'full' runs of the same episodes (campaign_v3_runs.csv.gz). Per cohort and
configuration: paired verified-recovery difference (handler minus full, eps_T = 0) and comfort
difference (degree-hours), with 95% intervals from a window-cluster bootstrap (resample windows,
then episodes within each; 4,000 resamples, seed 20261206). Also lists the window-seed pairs whose
recovery changed, because the effects are clustered by window. Development windows only.

    python scripts/simulation/summarize_comfort_handler.py
Writes reports/experiments/comfort_handler_effects.json
"""
import json

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

CONFIGS = ('k05', 'k1', 'k1_nobias', 'k1_nobias_cap02', 'k1_nobias_cap015')
RESAMPLES, SEED = 4000, 20261206


def cluster_ci(frame, column, rng):
    groups = [g.to_numpy() for _, g in frame.groupby('start')[column]]
    boots = [np.concatenate([groups[j][rng.integers(len(groups[j]), size=len(groups[j]))]
                             for j in rng.integers(len(groups), size=len(groups))]).mean() for _ in range(RESAMPLES)]
    return [float(q) for q in np.quantile(boots, [.025, .975])]


def main():
    campaign = pd.read_csv(ROOT / 'reports/experiments/campaign_v3_runs.csv.gz', low_memory=False).set_index('id')
    campaign = campaign[['start', 'seed', 'restored', 'comfort_dh']].rename(
        columns={'restored': 'restored_full', 'comfort_dh': 'comfort_full'})
    rng = np.random.default_rng(SEED)
    report = {}
    for config in CONFIGS:
        rows = [json.loads(p.read_text(encoding='utf-8'))
                for p in sorted((ROOT / 'outputs/comfort_handler' / config).glob('*.json'))]
        frame = pd.DataFrame(rows).set_index('id').join(campaign)
        frame['recovery_diff'] = frame.restored.fillna(0) - frame.restored_full
        frame['comfort_diff'] = frame.comfort_dh - frame.comfort_full
        cohorts = {}
        for (study, condition), group in frame.groupby(['study', 'condition']):
            changed = group.groupby(['start', 'seed']).recovery_diff.sum()
            cohorts[f'{study}/{condition}'] = dict(
                episodes=len(group), windows=int(group.start.nunique()),
                recovery_full=float(group.restored_full.mean()), recovery_handler=float(group.restored.fillna(0).mean()),
                recovery_diff=float(group.recovery_diff.mean()), recovery_ci95=cluster_ci(group, 'recovery_diff', rng),
                comfort_diff_dh=float(group.comfort_diff.mean()), comfort_ci95=cluster_ci(group, 'comfort_diff', rng),
                changed_window_seeds={f'{s}/{d}': int(v) for (s, d), v in changed.items() if v != 0})
        report[config] = cohorts
    out = ROOT / 'reports/experiments/comfort_handler_effects.json'
    out.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    for config, cohorts in report.items():
        print(config)
        for name, c in cohorts.items():
            print(f"  {name:36s} rec {c['recovery_diff']:+.3f} [{c['recovery_ci95'][0]:+.3f},{c['recovery_ci95'][1]:+.3f}]"
                  f"  comfort {c['comfort_diff_dh']:+.2f} [{c['comfort_ci95'][0]:+.2f},{c['comfort_ci95'][1]:+.2f}]")


if __name__ == '__main__':
    main()
