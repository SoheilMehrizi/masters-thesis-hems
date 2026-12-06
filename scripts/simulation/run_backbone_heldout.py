"""P8.11 held-out backbone comparison on the fixed workflow (frozen: configs/simulation/backbone_freeze_v1.json).

Researcher instruction 2026-12-06: "complete ... P8.11". Same 64 held-out episodes as the Jev test
(outputs/jev_heldout/cohort.json: 8 test windows x fresh seeds 2024/2025, neutral fixed-time
handover, clean condition, reference house), same workflow (full, hierarchical, D1 + D5), one arm
per backbone. The gpt-6-luna arm IS the Jev test's LLM-only arm (outputs/jev_heldout/llm_only),
reused unchanged; the other backbones run here. Seeds 2024/2025 unlock only while the Jev freeze is
valid (hems_sim.experiments.jev_freeze), so this study also needs it intact.

Runs are saved per (backbone, episode) and resumed; a backbone stops (episode discarded) on an
exhausted quota and the script ends, so the study resumes after a recharge.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_backbone_heldout.py --confirm-live
Then scripts/simulation/analyze_backbone_heldout.py. Receipt: reports/setup/backbone_heldout.json
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import sys
import time
import traceback

from hems_sim.paths import ROOT

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
FREEZE = ROOT / 'configs/simulation/backbone_freeze_v1.json'
COHORT = ROOT / 'outputs/jev_heldout/cohort.json'
OUT = ROOT / 'outputs/backbone_heldout'


def load_backbone_freeze():
    """Validated backbone freeze (status, approval, file hashes, cohort hash, Jev freeze)."""
    from hems_sim.experiments.jev_freeze import load_jev_freeze
    from hems_sim.experiments.protocol_freeze import file_digest
    manifest = json.loads(FREEZE.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise SystemExit('Backbone freeze is not an approved frozen design')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise SystemExit(f'Backbone frozen file changed after the freeze: {relative}')
    if sha256(COHORT.read_bytes()).hexdigest() != manifest['held_out']['cohort_sha256']:
        raise SystemExit('The held-out cohort differs from the frozen one')
    if load_jev_freeze() is None:
        raise SystemExit('The fresh test seeds need the Jev freeze')
    return manifest


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # provider errors may contain non-ASCII text
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--budget', type=int, help='call cap per backbone (default 40 per episode)')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live models without --confirm-live')
    manifest = load_backbone_freeze()
    from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
    from hems_sim.controllers.chat_endpoint import ChatEndpoint
    from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
    from hems_sim.experiments.home_runtime import run_home
    from run_live_h1 import BudgetedProvider, QuotaGuard
    design = manifest['design']
    if WORKFLOW_PROMPT_VERSION != design['workflow_prompt_version']:
        raise SystemExit('Workflow prompt version differs from the frozen design')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    known = {m['model']: m['usable_protocol'] for m in json.loads(
        (ROOT / 'reports/setup/model_connectivity.json').read_text())['models']}
    entries = json.loads(COHORT.read_text())['entries']
    options = dict(split=manifest['held_out']['split'], **design['run_options'])
    receipt_path = ROOT / 'reports/setup/backbone_heldout.json'
    receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else dict(sessions=[])
    session = dict(started_at_utc=datetime.now(timezone.utc).isoformat(), freeze_id=manifest['freeze_id'],
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION, backbones={}, stopped=None)
    for backbone in design['run_backbones']:
        guard = QuotaGuard(ChatEndpoint(settings.base_url, backbone, api_key=key,
                                        protocol=known.get(backbone) or settings.protocol))
        provider = BudgetedProvider(guard, args.budget or 40 * len(entries))
        slug = ''.join(c if c.isalnum() else '-' for c in backbone)
        folder = OUT / slug
        folder.mkdir(parents=True, exist_ok=True)
        runs = []
        for entry in entries:
            name = f"{entry['start']}-{entry['seed']}-{entry['scenario']}"
            path = folder / f'{name}.json'
            record = dict(episode=name, path=str(path.relative_to(ROOT)))
            if path.exists():
                runs.append(dict(record, status='completed', resumed=True))
                continue
            handover = dict(step=entry['step'], actions=entry['actions'], state_digest=entry['state_digest'],
                            source='jev_heldout_v1')
            calls_before, refused_before = provider.calls, provider.refused
            try:
                run = run_home(start=entry['start'], seed=entry['seed'], scenario=entry['scenario'], method='full',
                               handover=handover, model_provider=provider, topology=design['topology'],
                               decision_points=tuple(design['decision_points']), **options)
                if guard.exhausted or provider.refused > refused_before:
                    session['stopped'] = f'{backbone}: ' + (guard.exhausted or 'call budget exhausted')
                    record.update(status='stopped')
                else:
                    run['backbone_heldout'] = dict(backbone=backbone, freeze_id=manifest['freeze_id'])
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=provider.calls - calls_before)
            except Exception as error:  # retained in the denominator as not restored
                record.update(status='failed',
                              error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                              traceback=traceback.format_exc().replace(key, '[REDACTED]'))
                if guard.exhausted:
                    session['stopped'] = f'{backbone}: {guard.exhausted}'
                    record['status'] = 'stopped'
                else:
                    path.with_suffix('.failed.json').write_text(json.dumps(record, indent=1) + '\n', encoding='utf-8')
            runs.append(record)
            print(backbone, name, record['status'], f'calls={provider.calls}', flush=True)
            if session['stopped']:
                break
        session['backbones'][backbone] = dict(calls=provider.calls, refused=provider.refused, runs=runs)
        if session['stopped']:
            print('STOPPED:', session['stopped'].replace(key, '[REDACTED]'), flush=True)
            break
    session['wall_seconds'] = time.monotonic() - started
    receipt['sessions'].append(session)
    receipt_path.write_text(json.dumps(receipt, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
