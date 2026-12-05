"""Logged rerun of infrastructure-invalid held-out runs (protocol section 5, decision 2026-12-05).

Rule, applied to every method alike: a run is rerun only if it failed before its first
controlled hour because a per-house setup artefact was missing (error text
'has no fitted policy'). On 2026-12-05 this hit the three reference-paper diagnosers
(DBN, EECL, Agentic FDD) on the three held-out test houses: their per-house fit
(fit_reference_diagnosers.py, fit/calibration windows only) had not been run before
the campaign. The fit is now in configs/simulation/reference_diagnosers_v1_test.json.

The original failed records are moved, unchanged, to outputs/campaign/<campaign>_rerun_originals/;
the rerun results take their place under the same job id, and every rerun is listed in
reports/experiments/<campaign>_reruns.json.

    python scripts/simulation/rerun_heldout_failed.py heldout_v1 --workers 12
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
import shutil
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
import run_campaign  # noqa: E402

RULE = 'has no fitted policy'
RESULT_FIELDS = {'status', 'error', 'wall_seconds', 'code', 'metrics', 'rows', 'decisions', 'contract',
                 'workflow_version', 'plan_stats', 'probes_used', 'probe_magnitudes', 'climate',
                 'ev_capacity_kwh', 'ev_tolerance_kwh', 'contract_history', 'evaluator'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('campaign')
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    folder = ROOT / 'outputs/campaign' / args.campaign
    originals = ROOT / 'outputs/campaign' / f'{args.campaign}_rerun_originals'
    originals.mkdir(exist_ok=True)
    planned = {job['id']: job for job in run_campaign.plan_heldout()}
    targets = []
    for entry in os.scandir(folder):
        if not entry.name.endswith('.json') or entry.name == 'campaign_manifest.json':
            continue
        record = json.loads(open(entry.path, encoding='utf-8').read())
        if record.get('status') == 'failed' and RULE in (record.get('error') or ''):
            job = planned[record['id']]
            assert {k: v for k, v in record.items() if k not in RESULT_FIELDS} == job, record['id']
            targets.append((job, record))
    print(f'{len(targets)} runs match the rerun rule', flush=True)
    log = []
    with ProcessPoolExecutor(args.workers) as pool:
        futures = {pool.submit(run_campaign.execute, job): (job, record) for job, record in targets}
        for done, future in enumerate(as_completed(futures), 1):
            job, record = futures[future]
            result = future.result()
            shutil.move(str(folder / f"{job['id']}.json"), str(originals / f"{job['id']}.json"))
            (folder / f"{job['id']}.json").write_text(json.dumps(result, allow_nan=False), encoding='utf-8')
            log.append(dict(id=job['id'], method=job['method'], building=job.get('building'), study=job['study'],
                            original_error=record['error'], rerun_status=result['status'],
                            rerun_error=result.get('error'), rerun_code=result['code']))
            if done % 100 == 0 or result['status'] != 'completed':
                print(done, job['method'], result['status'], result.get('error', ''), flush=True)
    (ROOT / 'reports/experiments' / f'{args.campaign}_reruns.json').write_text(
        json.dumps(dict(rule=RULE, reruns=len(log), completed=sum(r['rerun_status'] == 'completed' for r in log),
                        runs=log), indent=1) + '\n', encoding='utf-8')
    print('finished', len(log), flush=True)


if __name__ == '__main__':
    main()
