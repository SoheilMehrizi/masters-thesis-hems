"""Held-out test of the Kalman temperature filter (frozen: configs/simulation/filter_freeze_v1.json).

Researcher instruction 2026-12-07: "add the kalman filter, and at the end provide another comparison
experiment to show improvement caused by this new modification". The development-selected filter
setting is compared with the 'full' workflow on the ONSET cohort (onset at 16, 32 transitions) of the 8
test windows x FRESH seeds (filter freeze; never used before) x the 24 campaign scenarios, reference
house, under the frozen conditions. Every run uses the campaign's own job execution (run_campaign.execute,
scripted model stand-in, no model calls); the filter arms differ only by
run_home(observation_filter=<frozen setting>). Recoverability from the evaluator-only oracle witness of
the same episode. The fresh seeds unlock only under the filter freeze (hems_sim.experiments.filter_freeze).

    set WORKERS=12 && python scripts/simulation/run_filter_heldout.py
Then scripts/simulation/analyze_filter_heldout.py
"""
from concurrent.futures import ProcessPoolExecutor
import functools
from hashlib import sha256
from itertools import product
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
FREEZE = ROOT / 'configs/simulation/filter_freeze_v1.json'
OUT = ROOT / 'outputs/filter_heldout'
ARMS = ('oracle_witness', 'full', 'full_filter', 'full_filter_margin')


def load_frozen():
    from hems_sim.experiments.filter_freeze import load_filter_freeze
    manifest = load_filter_freeze()
    if manifest is None:
        raise SystemExit('No filter freeze')
    return manifest


def jobs(manifest):
    from run_campaign import ALL_SCENARIOS
    held = manifest['held_out']
    out = []
    for condition, start, seed, scenario, arm in product(held['conditions'], held['windows'], held['seeds'],
                                                         ALL_SCENARIOS, ARMS):
        job = dict(study='filter_heldout', split=held['split'], tariff='tou', onset_step=16, ev_profile='varied',
                   condition=condition, start=start, seed=seed, scenario=scenario,
                   method='oracle_witness' if arm == 'oracle_witness' else 'full')
        job['id'] = sha256(json.dumps(dict(job, arm=arm), sort_keys=True).encode()).hexdigest()[:20]
        out.append((job, arm))
    return out


def run_one(item):
    import hems_sim.experiments.home_runtime as runtime
    import run_campaign as rc
    job, arm, setting, folder = item
    path = folder / f"{job['id']}.json"
    if path.exists():
        return 'resumed'
    original = runtime.run_home
    if arm in setting:
        runtime.run_home = functools.partial(original, observation_filter=setting[arm])
    try:
        result = rc.execute({k: v for k, v in job.items() if k != 'id'})
    finally:
        runtime.run_home = original
    result.update(id=job['id'], arm=arm)
    path.write_text(json.dumps(result, allow_nan=False) + '\n', encoding='utf-8')
    return result['status']


def main():
    manifest = load_frozen()
    OUT.mkdir(parents=True, exist_ok=True)
    items = [(job, arm, manifest['design']['arms'], OUT) for job, arm in jobs(manifest)]
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '4'))) as pool:
        statuses = list(pool.map(run_one, items, chunksize=8))
    counts = {s: statuses.count(s) for s in set(statuses)}
    receipt = dict(freeze_id=manifest['freeze_id'], runs=len(items), statuses=counts, held_out_used=True)
    (ROOT / 'reports/setup/filter_heldout.json').write_text(json.dumps(receipt, indent=1) + '\n', encoding='utf-8')
    print(receipt)


if __name__ == '__main__':
    main()
