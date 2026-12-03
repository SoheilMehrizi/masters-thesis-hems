"""Small live-LLM closed-loop pilot (researcher decision 2026-11-30).

Runs the whole-home `full` workflow with the GapGPT/Qwen provider on a few
approved development episodes and the identical scripted episodes for pairing.
A hard call budget stops further model calls; anything over budget is recorded
as provider_unavailable and handled by the normal fallback path. The test split
is never used. This is a behaviour/cost pilot, not a research result.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\pilot_live_home.py --confirm-live
    .\\.venv\\Scripts\\python.exe scripts\\simulation\\pilot_live_home.py --confirm-live --model gpt-6-luna --protocol chat

Any model in configs/simulation/model_registry.json can be used (same base URL and
key). Receipts: reports/setup/live_home_pilot_v2.json for the default model and
reports/setup/live_pilot_<model-slug>.json otherwise. Scripted arms are identical
across models and are reused from outputs/live_home_pilot_v2 when present.
"""
import argparse
from hashlib import sha256
import json
import time
import traceback
from datetime import datetime, timezone

from hems_sim.paths import ROOT
from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.controllers.model_protocol import ProviderError
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
from hems_sim.experiments.home_runtime import run_home

WINDOWS = (4344, 4512)
SCENARIOS = ('healthy', 'ev_power', 'cooling_capacity_035')


class BudgetedProvider:
    def __init__(self, endpoint, budget):
        self.endpoint, self.budget, self.calls, self.refused = endpoint, budget, 0, 0

    def __call__(self, system_prompt, user_message):
        if self.calls >= self.budget:
            self.refused += 1
            raise ProviderError('Pilot call budget exhausted')
        self.calls += 1
        return self.endpoint(system_prompt, user_message)


def summarize(run):
    events = run['coordination']['events']
    statuses = {}
    for event in events:
        statuses[event['status']] = statuses.get(event['status'], 0) + 1
    tokens = [(e.get('input_tokens'), e.get('output_tokens')) for e in events]
    return dict(metrics=run['metrics'],
                event_statuses=statuses, model_events=len(events),
                input_tokens=sum(t[0] or 0 for t in tokens), output_tokens=sum(t[1] or 0 for t in tokens),
                fallback_intervals=sum(1 for d in run['decisions'] if d.get('fallback')))


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true', help='Required: this spends API calls')
    # 6 episodes x ~36 calls; 230 leaves room for the whole second pilot.
    parser.add_argument('--budget', type=int, default=230)
    parser.add_argument('--tariff', choices=('flat', 'tou'), default='tou')
    parser.add_argument('--model', help='model ID (default: configs/simulation/gapgpt_model.json)')
    parser.add_argument('--protocol', choices=('chat', 'responses'),
                        help='API protocol (default: from model_connectivity.json, else gapgpt_model.json)')
    parser.add_argument('--episodes', help='subset, e.g. "4344:ev_power,4512:cooling_capacity_035"')
    parser.add_argument('--tag', help='repeat label (e.g. rep1): separate outputs and receipt, scripted arms reused')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    model = args.model or settings.model
    protocol = args.protocol
    connectivity = ROOT / 'reports/setup/model_connectivity.json'
    if protocol is None and connectivity.exists():
        known = {m['model']: m['usable_protocol'] for m in json.loads(connectivity.read_text())['models']}
        protocol = known.get(model)
    protocol = protocol or settings.protocol
    default = model == settings.model and not args.tag
    slug = ''.join(c if c.isalnum() else '-' for c in model)
    registry = {m['id']: m for m in json.loads((ROOT / 'configs/simulation/model_registry.json').read_text())['models']}
    entry = registry.get(model, {})
    if entry.get('excluded'):
        raise SystemExit(f'{model} is excluded: {entry["role"]}')
    if entry.get('endpoint') == '/v1/systemone':
        protocol = 'systemone'
        endpoint = JevEndpoint(settings.base_url, model, api_key=key)
    else:
        endpoint = ChatEndpoint(settings.base_url, model, api_key=key, protocol=protocol)
    provider = BudgetedProvider(endpoint, args.budget)
    scripted_dir = ROOT / 'outputs/live_home_pilot_v2'
    output = scripted_dir if default else ROOT / 'outputs/live_pilot' / slug / (args.tag or '')
    output.mkdir(parents=True, exist_ok=True)
    pairs = []
    chosen = None
    if args.episodes:
        chosen = {(int(w), s) for w, s in (item.split(':') for item in args.episodes.split(','))}
    for start in WINDOWS:
        for scenario in SCENARIOS:
            if chosen is not None and (start, scenario) not in chosen:
                continue
            pair = dict(split='development', start=start, seed=2022, scenario=scenario)
            for arm, model_provider in (('scripted', None), ('live', provider)):
                cached = scripted_dir / f'{start}-{scenario}-scripted.json'
                if arm == 'scripted' and not default and cached.exists():
                    run = json.loads(cached.read_text(encoding='utf-8'))
                    pair[arm] = dict(status='completed', path=str(cached.relative_to(ROOT)),
                                     sha256=sha256(cached.read_bytes()).hexdigest(), reused=True, **summarize(run))
                    continue
                try:
                    run = run_home(split='development', start=start, seed=2022, scenario=scenario, method='full',
                                   transitions=32, tariff=args.tariff, model_provider=model_provider)
                    path = output / f'{start}-{scenario}-{arm}.json'
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    pair[arm] = dict(status='completed', path=str(path.relative_to(ROOT)),
                                     sha256=sha256(path.read_bytes()).hexdigest(), **summarize(run))
                except Exception as error:  # retained in the denominator
                    pair[arm] = dict(status='failed',
                                     error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                                     traceback=traceback.format_exc().replace(key, '[REDACTED]'))
            pairs.append(pair)
            print(start, scenario, {arm: pair[arm].get('event_statuses', pair[arm]['status'])
                                    for arm in ('scripted', 'live')}, f'calls={provider.calls}', flush=True)
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), model=model,
                   base_url=settings.base_url, call_budget=args.budget, calls_made=provider.calls,
                   calls_refused_over_budget=provider.refused, tariff=args.tariff, held_out_used=False,
                   scope='behaviour and cost pilot; not a research comparison', pairs=pairs,
                   protocol=protocol, jev_decisions=getattr(endpoint, 'records', None), d5_payload='v2 (objective, noise-free scores, merged duplicates)',
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION,
                   wall_seconds=time.monotonic() - started, tag=args.tag, episodes=args.episodes)
    name = ('live_home_pilot_v2.json' if default else
            f'live_pilot_{slug}' + (f'_{args.tag}' if args.tag else '') + '.json')
    (ROOT / 'reports/setup' / name).write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
