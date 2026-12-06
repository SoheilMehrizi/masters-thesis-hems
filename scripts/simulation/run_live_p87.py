"""P8.7 live comparison: direct LLM scheduling vs LLM-orchestrated optimisation (2026-12-06).

Direct arm: method 'direct_llm' (controllers.direct_home) with a live model; the model chooses the
HVAC, battery and EV commands each hour, then the common safety gate applies.
Orchestrated arm: the full workflow with the SAME live model on the SAME episodes - reused from the
live H1 study (run_live_h1.py; same seeded 40-episode sample of handover_cohort_v3, clean condition,
reference house, development windows). Runs are saved one file per episode and resumed.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_live_p87.py --confirm-live --model gpt-6-luna --episodes 40

Stops at the first provider failure that looks like an exhausted quota, so no episode is
silently scored on fallbacks (researcher instruction 2026-12-06).
Receipt: reports/setup/live_p87_<model-slug>.json
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import sys
import time
import traceback

from hems_sim.paths import ROOT
from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.direct_home import PROMPT_VERSION
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
from hems_sim.experiments.home_runtime import run_home

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from run_live_h1 import BASE, COHORT, BudgetedProvider, sample  # noqa: E402

QUOTA_MARKERS = ('quota', 'insufficient', 'balance', 'credit', '402', '429')


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--model', required=True)
    parser.add_argument('--episodes', type=int, default=40)
    parser.add_argument('--budget', type=int, help='call cap (default: 16 per episode)')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    connectivity = ROOT / 'reports/setup/model_connectivity.json'
    known = {m['model']: m['usable_protocol'] for m in json.loads(connectivity.read_text())['models']} \
        if connectivity.exists() else {}
    protocol = known.get(args.model) or settings.protocol
    provider = BudgetedProvider(ChatEndpoint(settings.base_url, args.model, api_key=key, protocol=protocol),
                                args.budget or 16 * args.episodes)
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    output = ROOT / 'outputs/live_p87' / slug / PROMPT_VERSION / 'handover_cohort_v3'
    output.mkdir(parents=True, exist_ok=True)
    cohort = [e for e in json.loads(COHORT.read_text())['entries']
              if e.get('building') is None and e['condition'] == 'clean']
    records, stopped = [], None
    for item in sample(cohort, args.episodes):
        handover = dict(step=item['step'], actions=item['actions'], state_digest=item['state_digest'],
                        source='handover_cohort_v3')
        path = output / f"{item['start']}-{item['seed']}-{item['scenario']}-direct_llm.json"
        record = dict(start=item['start'], seed=item['seed'], scenario=item['scenario'], arm='direct_llm',
                      path=str(path.relative_to(ROOT)))
        if path.exists():
            record.update(status='completed', resumed=True, sha256=sha256(path.read_bytes()).hexdigest())
        else:
            before = provider.calls
            try:
                run = run_home(start=item['start'], seed=item['seed'], scenario=item['scenario'], method='direct_llm',
                               handover=handover, model_provider=provider, **BASE)
                events = run['coordination']['events']
                failures = [e for e in events if e.get('status') == 'provider_failure']
                if failures and any(m in (failures[0].get('detail') or '').lower() for m in QUOTA_MARKERS):
                    stopped = failures[0].get('detail')
                    record.update(status='stopped_quota', detail=stopped)
                else:
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=provider.calls - before,
                                  event_statuses={s: sum(e.get('status') == s for e in events)
                                                  for s in {e.get('status') for e in events}},
                                  comfort_degree_hours=run['metrics']['comfort_degree_hours'],
                                  energy_cost=run['metrics']['energy_cost'])
            except Exception as error:  # retained in the denominator
                record.update(status='failed', error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                              traceback=traceback.format_exc().replace(key, '[REDACTED]'))
        records.append(record)
        print(item['scenario'], item['start'], item['seed'], record['status'], f'calls={provider.calls}', flush=True)
        if stopped:
            print('STOPPED: provider reports an exhausted quota:', stopped, flush=True)
            break
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), model=args.model, protocol=protocol,
                   prompt_version=PROMPT_VERSION, cohort='handover_cohort_v3', condition='clean',
                   episodes=args.episodes, call_budget=provider.budget, calls_made=provider.calls,
                   calls_refused_over_budget=provider.refused, stopped_for_quota=stopped, held_out_used=False,
                   orchestrated_arm=f'outputs/live_h1/{slug}/d1-explicit-routes-v2/handover_cohort_v3/hierarchical',
                   runs=records, wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'live_p87_{slug}.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                                  encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
