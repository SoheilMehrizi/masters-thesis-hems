"""Live-LLM replication of H1 on the approved handover cohort (researcher decision 2026-12-03).

Both arms use the SAME live model: the full workflow and diagnosis-free replanning,
on episodes of configs/simulation/handover_cohort_v2.json (development windows only;
each takes over from the certified common violating state). A seeded sample,
stratified by scenario, keeps the call budget bounded. Runs are saved one file per
(episode, arm) and skipped when present, so the script resumes after a stop.
Recoverability labels come from the campaign's oracle witness for the same episodes.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_live_h1.py --confirm-live --model gpt-6-luna --episodes 40

Receipt: reports/setup/live_h1_<model-slug>.json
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

COHORT = ROOT / 'configs/simulation/handover_cohort_v2.json'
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
    provider = BudgetedProvider(endpoint, args.budget or 40 * 2 * args.episodes)
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    # Runs from an earlier workflow prompt are never resumed into a new study.
    output = ROOT / 'outputs/live_h1' / slug / WORKFLOW_PROMPT_VERSION
    output.mkdir(parents=True, exist_ok=True)
    cohort = [e for e in json.loads(COHORT.read_text())['entries'] if e['status'] == 'violating_handover']
    records = []
    for item in sample(cohort, args.episodes):
        handover = dict(step=item['step'], actions=item['actions'], state_digest=item['state_digest'],
                        source='handover_cohort_v2')
        for arm in ARMS:
            name = f"{item['start']}-{item['seed']}-{item['scenario']}-{arm}.json"
            path = output / name
            record = dict(start=item['start'], seed=item['seed'], scenario=item['scenario'], arm=arm,
                          trigger=item.get('trigger'), path=str(path.relative_to(ROOT)))
            if path.exists():
                record.update(status='completed', resumed=True, sha256=sha256(path.read_bytes()).hexdigest())
            else:
                calls_before = provider.calls
                try:
                    run = run_home(start=item['start'], seed=item['seed'], scenario=item['scenario'], method=arm,
                                   handover=handover, model_provider=provider, **BASE)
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
                   cohort='handover_cohort_v2', episodes=args.episodes, arms=list(ARMS),
                   call_budget=provider.budget, calls_made=provider.calls, calls_refused_over_budget=provider.refused,
                   jev_decisions=getattr(endpoint, 'records', None), held_out_used=False, runs=records,
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION,
                   wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'live_h1_{slug}.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                                encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
