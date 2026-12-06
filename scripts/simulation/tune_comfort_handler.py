"""Development tuning of the noise-aware comfort handler (researcher approval 2026-12-06).

Re-runs the full workflow WITH the handler (run_home(comfort_handler=...)) on the reference-house
development episodes that the campaign labelled 'reactive, recoverable' (eps_T = 0) in:
  main (clean), realistic (realistic), robustness (noise_low, noise_high, realistic,
  thermal_mismatch_plant, twin_mismatch) and handover_v3 (clean, realistic).
Each episode is rebuilt from the stored campaign job (same window, seed, scenario, condition,
handover) through run_campaign.execute, so the only difference from the stored 'full' run is the
handler. Verified recovery uses the frozen scorer (eps_T = 0). Development windows only; the
held-out windows are not touched. Runs are cached per configuration and resumed.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\tune_comfort_handler.py --config k1 --workers 4

Writes reports/experiments/comfort_handler_dev.json (all configurations evaluated so far).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import functools
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
import pandas as pd  # noqa: E402

from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))

CONFIGS = {
    'k0_bias': dict(k=0., bias=True),
    'k05': dict(k=.5, bias=True),
    'k1': dict(k=1., bias=True),
    'k2': dict(k=2., bias=True),
    'k1_nobias': dict(k=1., bias=False),
    # Narrower margin caps (2026-12-06): the 0.3 C cap left a 0.4 C target band in which the one-step
    # planner oscillated between the band edges in a high-gain winter window.
    'k1_nobias_cap02': dict(k=1., bias=False, margin_cap_c=.2),
    'k1_nobias_cap015': dict(k=1., bias=False, margin_cap_c=.15),
}
SELECTION = {('main', 'clean'), ('realistic', 'realistic'), ('robustness', 'noise_low'), ('robustness', 'noise_high'),
             ('robustness', 'realistic'), ('robustness', 'thermal_mismatch_plant'), ('robustness', 'twin_mismatch'),
             ('handover_v3', 'clean'), ('handover_v3', 'realistic')}
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
STORE = ROOT / 'outputs/campaign/campaign_v3'


def episodes():
    frame = pd.read_csv(ROOT / 'reports/experiments/campaign_v3_runs.csv.gz', low_memory=False)
    frame['condition'] = frame['condition'].fillna('clean')
    frame['building'] = frame['building'].fillna(REFERENCE)
    keep = frame[(frame.method == 'full') & (frame.building == REFERENCE) & (frame.cohort == 'reactive, recoverable')]
    keep = keep[[(s, c) in SELECTION for s, c in zip(keep.study, keep.condition)]]
    return keep


def run_one(item):
    import hems_sim.experiments.home_runtime as runtime
    import run_campaign as rc
    from summarize_campaign import scored_episode, scorer_parameters
    from hems_sim.evaluation.scorer import verified_recovery
    run_id, handler, out_path = item
    if os.path.exists(out_path):
        return json.loads(open(out_path, encoding='utf-8').read())
    stored = json.loads((STORE / f'{run_id}.json').read_text(encoding='utf-8'))
    job = {k: stored[k] for k in ('study', 'split', 'start', 'seed', 'scenario', 'method', 'tariff', 'onset_step',
                                  'condition', 'variant', 'building', 'ev_profile', 'topology', 'decision_points')
           if k in stored and stored[k] is not None}
    if job.get('building') == REFERENCE:
        job.pop('building')  # the campaign indexes the reference house as building None
    original = runtime.run_home
    runtime.run_home = functools.partial(original, comfort_handler=handler)
    try:
        result = rc.execute(job)
    finally:
        runtime.run_home = original
    row = dict(id=run_id, study=job['study'], condition=job.get('condition', 'clean'), scenario=job['scenario'],
               status=result['status'], error=result.get('error'))
    if result['status'] == 'completed':
        row.update(restored=float(verified_recovery(scored_episode(result), scorer_parameters(result))),
                   comfort_dh=sum(r['comfort'] for r in result['rows'] if r['scored']),
                   cost=sum(r.get('cost') or 0. for r in result['rows'] if r['scored']),
                   relaxed_hours=sum(1 for d in result.get('decisions', []) or []
                                     if (d.get('comfort_handler') or {}).get('relaxed')))
    with open(out_path, 'w', encoding='utf-8') as handle:
        handle.write(json.dumps(row) + '\n')
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', action='append', required=True, choices=sorted(CONFIGS))
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    base = episodes()
    report_path = ROOT / 'reports/experiments/comfort_handler_dev.json'
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for name in args.config:
        folder = ROOT / 'outputs/comfort_handler' / name
        folder.mkdir(parents=True, exist_ok=True)
        items = [(rid, CONFIGS[name], str(folder / f'{rid}.json')) for rid in base.id]
        with ProcessPoolExecutor(args.workers) as pool:
            rows = pd.DataFrame(list(pool.map(run_one, items, chunksize=8)))
        merged = rows.merge(base[['id', 'restored', 'comfort_dh', 'cost']].rename(
            columns={'restored': 'restored_full', 'comfort_dh': 'comfort_full', 'cost': 'cost_full'}), on='id')
        table = {}
        for (study, condition), group in merged.groupby(['study', 'condition']):
            table[f'{study}/{condition}'] = dict(
                episodes=len(group), failed=int((group.status != 'completed').sum()),
                recovery_handler=float(group.restored.fillna(0).mean()), recovery_full=float(group.restored_full.mean()),
                comfort_dh_handler=float(group.comfort_dh.mean()), comfort_dh_full=float(group.comfort_full.mean()),
                relaxed_hours=int(group.relaxed_hours.fillna(0).sum()))
        report[name] = dict(handler=CONFIGS[name], by_cohort=table)
        print(name, json.dumps(table, indent=1), flush=True)
    report_path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
