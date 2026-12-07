"""Development tuning of the Kalman temperature filter (researcher instruction 2026-12-07).

Re-runs the full workflow WITH the filter (run_home(observation_filter=...)) on the same
reference-house development episodes as tune_comfort_handler.py (campaign 'reactive, recoverable',
eps_T = 0), rebuilt from the stored campaign jobs, so the only difference from the stored 'full'
run is the filter. One fixed parameter set per configuration for every condition (the controller
is not told the noise level). Development windows only. Runs cached per configuration and resumed.

    .\.venv\Scripts\python.exe scripts\simulation\tune_observation_filter.py --config kf --workers 10

Writes reports/experiments/observation_filter_dev.json (all configurations evaluated so far).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
import pandas as pd  # noqa: E402

from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))

CONFIGS = {
    'kf': dict(sensor_std_c=.2, process_std_c=.15, bias=True),
    'kf_nobias': dict(sensor_std_c=.2, process_std_c=.15, bias=False),
    'kf_s01': dict(sensor_std_c=.1, process_std_c=.15, bias=True),
    'kf_s03': dict(sensor_std_c=.3, process_std_c=.15, bias=True),
    'kf_p03': dict(sensor_std_c=.2, process_std_c=.3, bias=True),
    'kf_nogate': dict(sensor_std_c=.2, process_std_c=.15, bias=True, gate_sigma=10., max_rejections=0),
    'kfa_p03': dict(adaptive_sensor=True, process_std_c=.3, bias=True),
    'kfa_p03_nogate': dict(adaptive_sensor=True, process_std_c=.3, bias=True, gate_sigma=10., max_rejections=0),
    # from here: filter active from the controller's first hour (warm-up hours passed through)
    'kfa2_nogate': dict(adaptive_sensor=True, process_std_c=.3, bias=True, gate_sigma=10., max_rejections=0),
    'kfa2_gate': dict(adaptive_sensor=True, process_std_c=.3, bias=True),
    # + chance-constraint margin from the filter's posterior std
    'kfa2_m1': dict(adaptive_sensor=True, process_std_c=.3, bias=True, gate_sigma=10., max_rejections=0,
                    margin_k=1., margin_cap_c=.2),
    'kfa2_m2': dict(adaptive_sensor=True, process_std_c=.3, bias=True, gate_sigma=10., max_rejections=0,
                    margin_k=2., margin_cap_c=.3),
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
    gated = []

    def filtered(*args, **kwargs):
        run = original(*args, observation_filter=handler, **kwargs)
        gated.append(sum(1 for r in run['rows'] if (r.get('temperature_filter') or {}).get('status')
                         in ('rejected', 'reinitialised')))
        return run
    runtime.run_home = filtered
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
                   rejected_hours=sum(gated))
    with open(out_path, 'w', encoding='utf-8') as handle:
        handle.write(json.dumps(row) + '\n')
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', action='append', required=True, choices=sorted(CONFIGS))
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    base = episodes()
    report_path = ROOT / 'reports/experiments/observation_filter_dev.json'
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for name in args.config:
        folder = ROOT / 'outputs/observation_filter' / name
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
                recovery_filter=float(group.restored.fillna(0).mean()), recovery_full=float(group.restored_full.mean()),
                comfort_dh_filter=float(group.comfort_dh.mean()), comfort_dh_full=float(group.comfort_full.mean()),
                rejected_hours=int(group.rejected_hours.fillna(0).sum()))
        report[name] = dict(observation_filter=CONFIGS[name], by_cohort=table)
        print(name, json.dumps(table, indent=1), flush=True)
    report_path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
