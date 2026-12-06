"""P7.9 / H5 step 5: the frozen Jev combination on fresh seeds of the held-out test windows.

Frozen design: configs/simulation/jev_freeze_v1.json (researcher decision 2026-12-06,
"Freeze Jev at D1"). Two arms on the SAME episodes, same live LLM, full workflow,
hierarchical topology, decision points D1 and D5, clean condition, reference house:
  llm_only : the LLM answers D1 and D5;
  jev_D1   : Jev Replace at D1 (no gate), the LLM answers D5.
Episodes: a seeded, scenario-stratified sample of the neutral fixed-time handover construction
(build_handover_cohort_v3.build, unchanged) on the 8 test windows x fresh seeds 2024/2025 x the
17 handover faults. Seeds 2024/2025 unlock only under the valid Jev freeze.

Stages:
  prepare : (offline) builds the handover entries of the sampled episodes and runs the
            evaluator-only oracle witness on each (recoverability labels, no model calls).
  live    : runs both arms per episode (llm_only first, then jev_D1), saved per episode and
            resumed; stops and discards the episode on an exhausted quota or call budget.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_jev_heldout.py --stage prepare
    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_jev_heldout.py --stage live --confirm-live
Then: scripts/simulation/analyze_jev_heldout.py (frozen analysis).
Receipt: reports/setup/jev_heldout_<llm-slug>.json
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
import os
import sys
import time
import traceback

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
OUT = ROOT / 'outputs/jev_heldout'
ARMS = ('llm_only', 'jev_D1')


def freeze():
    from hems_sim.experiments.jev_freeze import load_jev_freeze
    manifest = load_jev_freeze()
    if manifest is None:
        raise SystemExit('The Jev held-out test needs a valid Jev freeze (configs/simulation/jev_freeze_v1.json)')
    return manifest


def episodes(manifest):
    """The frozen seeded, scenario-stratified sample (keys only; no outcome is used)."""
    from build_handover_cohort_v3 import FAULTS
    from run_live_h1 import sample
    held = manifest['held_out']
    keys = [dict(start=s, seed=d, scenario=f) for s, d, f in product(held['windows'], held['seeds'], FAULTS)]
    return sample(keys, held['episodes'], seed=held['sample_seed'])


def base(manifest):
    return dict(split=manifest['held_out']['split'], **manifest['design']['run_options'])


class Switch:
    """The provider of the arm being run (one call budget over both arms)."""
    provider = None

    def __call__(self, system_prompt, user_message):
        return self.provider(system_prompt, user_message)


def episode_name(item):
    return f"{item['start']}-{item['seed']}-{item['scenario']}"


def _build(job):
    from build_handover_cohort_v3 import build
    item, split = job
    return build(('clean', None, item['start'], item['seed'], item['scenario'], split))


def _oracle(job):
    from hems_sim.experiments.home_runtime import run_home
    entry, options, folder = job
    path = folder / f"{episode_name(entry)}.json"
    if not path.exists():
        handover = dict(step=entry['step'], actions=entry['actions'], state_digest=entry['state_digest'],
                        source='jev_heldout_v1')
        run = run_home(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'], method='oracle_witness',
                       handover=handover, **options)
        path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
    return path.name


def prepare(manifest, workers):
    chosen = episodes(manifest)
    cohort_path = OUT / 'cohort.json'
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'oracle').mkdir(exist_ok=True)
    if not cohort_path.exists():
        with ProcessPoolExecutor(workers) as pool:
            entries = list(pool.map(_build, [(c, manifest['held_out']['split']) for c in chosen]))
        cohort_path.write_text(json.dumps(dict(version='jev_heldout_v1', construction='handover_cohort_v3 build()',
                                               freeze_id=manifest['freeze_id'], split=manifest['held_out']['split'],
                                               entries=entries), indent=1) + '\n',
                               encoding='utf-8')
    entries = json.loads(cohort_path.read_text())['entries']
    assert [episode_name(e) for e in entries] == [episode_name(e) for e in chosen], 'cohort does not match the sample'
    options = base(manifest)
    with ProcessPoolExecutor(workers) as pool:
        done = list(pool.map(_oracle, [(e, options, OUT / 'oracle') for e in entries]))
    print(f'{len(entries)} handover entries, {len(done)} oracle runs;',
          'cohort sha256', sha256(cohort_path.read_bytes()).hexdigest()[:16])


def live(manifest, args):
    from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
    from hems_sim.controllers.chat_endpoint import ChatEndpoint
    from hems_sim.controllers.jev_endpoint import JevEndpoint
    from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
    from hems_sim.experiments.home_runtime import run_home
    from run_live_h1 import BudgetedProvider, QuotaGuard
    from run_live_jev import PointRouter
    started = time.monotonic()
    design = manifest['design']
    if WORKFLOW_PROMPT_VERSION != design['workflow_prompt_version']:
        raise SystemExit('Workflow prompt version differs from the frozen design')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    connectivity = ROOT / 'reports/setup/model_connectivity.json'
    known = {m['model']: m['usable_protocol'] for m in json.loads(connectivity.read_text())['models']} \
        if connectivity.exists() else {}
    llm = design['llm']
    protocol = known.get(llm) or settings.protocol
    jev_endpoint = JevEndpoint(settings.base_url, design['jev'], api_key=key)
    llm_guard = QuotaGuard(ChatEndpoint(settings.base_url, llm, api_key=key, protocol=protocol))
    jev_guard = QuotaGuard(jev_endpoint)
    providers = dict(llm_only=llm_guard,
                     jev_D1=PointRouter(jev_guard, llm_guard, tuple(design['jev_points']), None, jev_endpoint))
    entries = json.loads((OUT / 'cohort.json').read_text())['entries']
    switch = Switch()
    budget = BudgetedProvider(switch, args.budget or 40 * len(ARMS) * len(entries))
    options = base(manifest)
    records, stopped = [], None
    for entry in entries:
        handover = dict(step=entry['step'], actions=entry['actions'], state_digest=entry['state_digest'],
                        source='jev_heldout_v1')
        for arm in ARMS:
            path = OUT / arm / f"{episode_name(entry)}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            record = dict(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'], arm=arm,
                          path=str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path))
            if path.exists():
                record.update(status='completed', resumed=True, sha256=sha256(path.read_bytes()).hexdigest())
                records.append(record)
                continue
            switch.provider = providers[arm]
            calls_before, refused_before, jev_before = budget.calls, budget.refused, len(jev_endpoint.records)
            routed_before = len(providers['jev_D1'].routed)
            try:
                run = run_home(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'], method='full',
                               handover=handover, model_provider=budget, topology=design['topology'],
                               decision_points=tuple(design['decision_points']), **options)
                exhausted = llm_guard.exhausted or jev_guard.exhausted
                if exhausted or budget.refused > refused_before:
                    stopped = exhausted or 'call budget exhausted'
                    record.update(status='stopped', detail=stopped)
                else:
                    run['jev_heldout'] = dict(arm=arm, freeze_id=manifest['freeze_id'],
                                              jev_answers=jev_endpoint.records[jev_before:] if arm != 'llm_only' else [],
                                              routing=providers['jev_D1'].routed[routed_before:]
                                              if arm != 'llm_only' else [])
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=budget.calls - calls_before)
            except Exception as error:  # retained in the denominator
                record.update(status='failed',
                              error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                              traceback=traceback.format_exc().replace(key, '[REDACTED]'))
                if llm_guard.exhausted or jev_guard.exhausted:
                    stopped = llm_guard.exhausted or jev_guard.exhausted
                    record.update(status='stopped', detail=stopped)
            if record['status'] == 'failed':
                path.with_suffix('.failed.json').write_text(json.dumps(record, indent=1) + '\n', encoding='utf-8')
            records.append(record)
            print(entry['scenario'], entry['start'], entry['seed'], arm, record['status'], f'calls={budget.calls}',
                  flush=True)
            if stopped:
                break
        if stopped:
            print('STOPPED:', stopped, flush=True)
            break
    slug = ''.join(c if c.isalnum() else '-' for c in llm)
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), freeze_id=manifest['freeze_id'],
                   llm=llm, jev=design['jev'], arms=list(ARMS), episodes=len(entries), call_budget=budget.budget,
                   calls_made=budget.calls, calls_refused_over_budget=budget.refused, stopped=stopped,
                   held_out_used=True, workflow_prompt_version=WORKFLOW_PROMPT_VERSION, runs=records,
                   wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'jev_heldout_{slug}.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                                     encoding='utf-8')
    print('calls made:', budget.calls, 'refused:', budget.refused)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', choices=('prepare', 'live'), required=True)
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--budget', type=int, help='call cap over both providers (default 40 per episode-arm)')
    args = parser.parse_args()
    manifest = freeze()
    if args.stage == 'prepare':
        prepare(manifest, args.workers)
    else:
        if not args.confirm_live:
            raise SystemExit('Refusing to call the live models without --confirm-live')
        live(manifest, args)


if __name__ == '__main__':
    main()
