"""Held-out test of the comfort handler (frozen: configs/simulation/handler_freeze_v1.json).

Researcher instruction 2026-12-06/07: close the realistic-condition recovery gap (task 2). The
development-selected handler setting is compared with the frozen 'full' workflow on the ONSET cohort
(onset at 16, 32 transitions, the campaign's realistic-study construction) of the 8 test windows x
seeds 2024/2025 x the 24 campaign scenarios, reference house, under four conditions: realistic
(primary), noise_low, noise_high and clean. Every run uses the campaign's own job execution
(run_campaign.execute, scripted model stand-in, no model calls); the handler arm differs only by
run_home(comfort_handler=<frozen setting>). Recoverability from the evaluator-only oracle witness
of the same episode. Seeds 2024/2025 unlock under the Jev freeze (hems_sim.experiments.jev_freeze).

    set WORKERS=12 && python scripts/simulation/run_handler_heldout.py
Then scripts/simulation/analyze_handler_heldout.py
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
FREEZE = ROOT / 'configs/simulation/handler_freeze_v1.json'
OUT = ROOT / 'outputs/handler_heldout'
ARMS = ('oracle_witness', 'full', 'full_handler')


def load_handler_freeze():
    from hems_sim.experiments.jev_freeze import load_jev_freeze
    from hems_sim.experiments.protocol_freeze import file_digest
    manifest = json.loads(FREEZE.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise SystemExit('Handler freeze is not an approved frozen design')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise SystemExit(f'Handler frozen file changed after the freeze: {relative}')
    if load_jev_freeze() is None:
        raise SystemExit('The fresh test seeds need the Jev freeze')
    return manifest


def jobs(manifest):
    from run_campaign import ALL_SCENARIOS
    held = manifest['held_out']
    out = []
    for condition, start, seed, scenario, arm in product(held['conditions'], held['windows'], held['seeds'],
                                                         ALL_SCENARIOS, ARMS):
        job = dict(study='handler_heldout', split=held['split'], tariff='tou', onset_step=16, ev_profile='varied',
                   condition=condition, start=start, seed=seed, scenario=scenario,
                   method='oracle_witness' if arm == 'oracle_witness' else 'full')
        job['id'] = sha256(json.dumps(dict(job, arm=arm), sort_keys=True).encode()).hexdigest()[:20]
        out.append((job, arm))
    return out


def run_one(item):
    import hems_sim.experiments.home_runtime as runtime
    import run_campaign as rc
    job, arm, handler, folder = item
    path = folder / f"{job['id']}.json"
    if path.exists():
        return 'resumed'
    original = runtime.run_home
    if arm == 'full_handler':
        runtime.run_home = functools.partial(original, comfort_handler=handler)
    try:
        result = rc.execute({k: v for k, v in job.items() if k != 'id'})
    finally:
        runtime.run_home = original
    result.update(id=job['id'], arm=arm)
    path.write_text(json.dumps(result, allow_nan=False) + '\n', encoding='utf-8')
    return result['status']


def main():
    manifest = load_handler_freeze()
    OUT.mkdir(parents=True, exist_ok=True)
    items = [(job, arm, manifest['design']['handler'], OUT) for job, arm in jobs(manifest)]
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '4'))) as pool:
        statuses = list(pool.map(run_one, items, chunksize=8))
    counts = {s: statuses.count(s) for s in set(statuses)}
    receipt = dict(freeze_id=manifest['freeze_id'], runs=len(items), statuses=counts, held_out_used=True)
    (ROOT / 'reports/setup/handler_heldout.json').write_text(json.dumps(receipt, indent=1) + '\n', encoding='utf-8')
    print(receipt)


if __name__ == '__main__':
    main()
