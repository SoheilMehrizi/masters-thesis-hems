"""Live-LLM replication of H1 on the approved handover cohort (researcher decision 2026-12-03).

Both arms use the SAME live model: the full workflow and diagnosis-free replanning,
on reference-house episodes of configs/simulation/handover_cohort_v3.json (the neutral
fixed-time handover approved 2026-12-04; development windows only; each takes over from
the certified common state). A seeded sample,
stratified by scenario, keeps the call budget bounded. Runs are saved one file per
(episode, arm) and skipped when present, so the script resumes after a stop.
Recoverability labels come from the campaign's oracle witness for the same episodes.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_live_h1.py --confirm-live --model gpt-6-luna --episodes 40

Receipt: reports/setup/live_h1_<model-slug>_<topology>[-d2].json
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import time
import traceback

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
from hems_sim.experiments.home_runtime import run_home

COHORT = ROOT / 'configs/simulation/handover_cohort_v3.json'
ARMS = ('full', 'diagnosis_free')
BASE = dict(split='development', tariff='tou', onset_step=16, ev_profile='varied', transitions=32)


class BudgetedProvider:
    def __init__(self, provider, budget):
        self.provider, self.budget, self.calls, self.refused = provider, budget, 0, 0

    def __call__(self, system_prompt, user_message):
        from hems_sim.controllers.model_protocol import ProviderError
        if self.calls >= self.budget:
            self.refused += 1
            raise ProviderError('Pilot call budget exhausted')
        self.calls += 1
        return self.provider(system_prompt, user_message)


QUOTA_MARKERS = ('quota', 'insufficient', 'balance', 'credit', ' 402', ' 403', ' 429')


class QuotaGuard:
    """Remembers a provider error that looks like an exhausted balance (added 2026-12-06).

    The run in which it happens is discarded and the study stops, so no episode is scored on
    fallbacks caused by an empty account (the 2026-12-05 incident)."""

    def __init__(self, provider):
        self.provider, self.exhausted = provider, None

    def __call__(self, system_prompt, user_message):
        from hems_sim.controllers.model_protocol import ProviderError
        try:
            return self.provider(system_prompt, user_message)
        except ProviderError as error:
            text = ' ' + str(error).lower()
            if any(marker in text for marker in QUOTA_MARKERS) and 'budget exhausted' not in text:
                self.exhausted = self.exhausted or str(error)[:300]
            raise


def sample(entries, count, seed=2022):
    """Seeded, scenario-stratified sample (round-robin over scenarios)."""
    rng = np.random.default_rng(seed)
    by_scenario = {}
    for entry in entries:
        by_scenario.setdefault(entry['scenario'], []).append(entry)
    for group in by_scenario.values():
        rng.shuffle(group)
    chosen, order = [], sorted(by_scenario)
    while len(chosen) < count and any(by_scenario.values()):
        for scenario in order:
            if by_scenario[scenario] and len(chosen) < count:
                chosen.append(by_scenario[scenario].pop())
    return sorted(chosen, key=lambda e: (e['scenario'], e['start'], e['seed']))


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--model', required=True)
    parser.add_argument('--episodes', type=int, default=40, help='handover episodes (x2 arms, ~30 calls each)')
    parser.add_argument('--budget', type=int, help='call cap (default: 40 per episode-arm)')
    parser.add_argument('--topology', choices=('centralized', 'hierarchical', 'decentralized'), default='hierarchical')
    parser.add_argument('--with-d2', action='store_true', help='consult decision D2 (diagnosis check) in the full arm')
    parser.add_argument('--no-diagnosis-in-payload', action='store_true',
                        help='ablation C3: the model never sees the diagnosis (planning still uses it)')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    registry = {m['id']: m for m in json.loads((ROOT / 'configs/simulation/model_registry.json').read_text())['models']}
    entry = registry.get(args.model, {})
    if entry.get('excluded'):
        raise SystemExit(f'{args.model} is excluded')
    connectivity = ROOT / 'reports/setup/model_connectivity.json'
    known = {m['model']: m['usable_protocol'] for m in json.loads(connectivity.read_text())['models']} \
        if connectivity.exists() else {}
    if entry.get('endpoint') == '/v1/systemone':
        protocol, endpoint = 'systemone', JevEndpoint(settings.base_url, args.model, api_key=key)
    else:
        protocol = known.get(args.model) or settings.protocol
        endpoint = ChatEndpoint(settings.base_url, args.model, api_key=key, protocol=protocol)
    guard = QuotaGuard(endpoint)
    provider = BudgetedProvider(guard, args.budget or 40 * 2 * args.episodes)
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    # Runs from an earlier workflow prompt are never resumed into a new study.
    variant = args.topology + ('-d2' if args.with_d2 else '') + ('-nodiag' if args.no_diagnosis_in_payload else '')
    output = ROOT / 'outputs/live_h1' / slug / WORKFLOW_PROMPT_VERSION / 'handover_cohort_v3' / variant
    output.mkdir(parents=True, exist_ok=True)
    cohort = [e for e in json.loads(COHORT.read_text())['entries']
              if e.get('building') is None and e['condition'] == 'clean']
    records, stopped = [], None
    for item in sample(cohort, args.episodes):
        if stopped:
            break
        handover = dict(step=item['step'], actions=item['actions'], state_digest=item['state_digest'],
                        source='handover_cohort_v3')
        for arm in ARMS:
            name = f"{item['start']}-{item['seed']}-{item['scenario']}-{arm}.json"
            path = output / name
            record = dict(start=item['start'], seed=item['seed'], scenario=item['scenario'], arm=arm,
                          violating_at_handover=item.get('violating_at_handover'), path=str(path.relative_to(ROOT)))
            if path.exists():
                record.update(status='completed', resumed=True, sha256=sha256(path.read_bytes()).hexdigest())
            else:
                calls_before = provider.calls
                try:
                    run = run_home(start=item['start'], seed=item['seed'], scenario=item['scenario'], method=arm,
                                   handover=handover, model_provider=provider, topology=args.topology,
                                   decision_points=('D1', 'D2', 'D5') if args.with_d2 else ('D1', 'D5'),
                                   payload_ablation='no_diagnosis' if args.no_diagnosis_in_payload else None, **BASE)
                    if guard.exhausted:
                        stopped = guard.exhausted
                        record.update(status='stopped_quota', detail=stopped)
                        records.append(record)
                        print('STOPPED: provider reports an exhausted quota:', stopped, flush=True)
                        break
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    events = run['coordination']['events']
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=provider.calls - calls_before,
                                  event_statuses={s: sum(e.get('status') == s for e in events)
                                                  for s in {e.get('status') for e in events}},
                                  comfort_degree_hours=run['metrics']['comfort_degree_hours'],
                                  energy_cost=run['metrics']['energy_cost'])
                except Exception as error:  # retained in the denominator
                    record.update(status='failed',
                                  error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                                  traceback=traceback.format_exc().replace(key, '[REDACTED]'))
            records.append(record)
            print(item['scenario'], item['start'], item['seed'], arm, record['status'],
                  f'calls={provider.calls}', flush=True)
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), model=args.model, protocol=protocol,
                   cohort='handover_cohort_v3', topology=args.topology, with_d2=args.with_d2, episodes=args.episodes, arms=list(ARMS),
                   call_budget=provider.budget, calls_made=provider.calls, calls_refused_over_budget=provider.refused,
                   jev_decisions=getattr(endpoint, 'records', None), held_out_used=False, runs=records,
                   stopped_for_quota=stopped,
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION,
                   wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'live_h1_{slug}_{variant}.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                                encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
