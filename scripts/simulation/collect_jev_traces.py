"""P7.9 / H5: collect live Jev decision traces on fit and calibration windows (2026-12-06).

Jev (typesafe/jev-1.14, GapGPT /v1/systemone) answers every workflow decision (D1 route,
D2 diagnostic tool, D5 intervention) of full-workflow episodes on the fit and calibration
windows of stratified_split_v2 (reference house, seed 2022, clean condition, fixed EV profile,
TOU tariff, onset at local hour 16, 32 transitions). The plain configuration is used so every
offered choice can be replayed exactly on the plant (label_jev_traces.py).

Each episode is saved once (run record + Jev's choice, confidence and probabilities per
request) and skipped when present, so the script resumes. It stops at the first provider
error that looks like an exhausted quota and discards that episode (researcher instruction
2026-12-06). No development or test window is touched.

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\collect_jev_traces.py --confirm-live

Receipt: reports/setup/jev_traces_<model-slug>.json
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import sys
import time
import traceback

from hems_sim.paths import ROOT
from hems_sim.controllers.agent_workflow import WORKFLOW_PROMPT_VERSION
from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
from hems_sim.experiments.home_runtime import run_home

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from run_live_h1 import BudgetedProvider, QuotaGuard  # noqa: E402

MODEL = 'typesafe/jev-1.14'
SPLITS = ('fit', 'calibration')
SEED = 2022
# Routine (healthy and pre-onset hours), supported faults and an unmodelled compound fault
# (ambiguous diagnoses) - the three trace cases of calibrate_jev_gates.
SCENARIOS = ('healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge',
             'cooling_and_battery')
BASE = dict(transitions=32, tariff='tou', onset_step=16, method='full', decision_points=('D1', 'D2', 'D5'))


def episodes():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    return [(name, start, scenario) for name in SPLITS for start in split['physical_group_starts'][name]
            for scenario in SCENARIOS]


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--model', default=MODEL)
    parser.add_argument('--budget', type=int, default=3000, help='Jev call cap for this invocation')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    endpoint = JevEndpoint(settings.base_url, args.model, api_key=key)
    guard = QuotaGuard(endpoint)
    provider = BudgetedProvider(guard, args.budget)
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    output = ROOT / 'outputs/jev_traces' / slug / WORKFLOW_PROMPT_VERSION
    records, stopped = [], None
    for split, start, scenario in episodes():
        path = output / split / f'{start}-{SEED}-{scenario}.json'
        record = dict(split=split, start=start, seed=SEED, scenario=scenario, path=str(path.relative_to(ROOT)))
        if path.exists():
            record.update(status='completed', resumed=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            calls_before, jev_before, refused_before = provider.calls, len(endpoint.records), provider.refused
            try:
                run = run_home(split=split, start=start, seed=SEED, scenario=scenario, model_provider=provider, **BASE)
                if guard.exhausted:
                    stopped = guard.exhausted
                    record.update(status='stopped_quota', detail=stopped)
                elif provider.refused > refused_before:
                    # Fix 2026-12-06: an episode that hit the call cap ran on fallbacks; discard it and stop.
                    stopped = 'call budget exhausted'
                    record.update(status='stopped_budget')
                else:
                    jev = endpoint.records[jev_before:]
                    path.write_text(json.dumps(dict(run=run, jev=jev, model=args.model), allow_nan=False) + '\n',
                                    encoding='utf-8')
                    events = run['coordination']['events']
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=provider.calls - calls_before, jev_answers=len(jev),
                                  event_statuses={s: sum(e.get('status') == s for e in events)
                                                  for s in {e.get('status') for e in events}})
            except Exception as error:  # retained in the receipt
                record.update(status='failed', error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                              traceback=traceback.format_exc().replace(key, '[REDACTED]'))
        records.append(record)
        print(split, start, scenario, record['status'], f'calls={provider.calls}', flush=True)
        if stopped:
            print('STOPPED:', stopped, flush=True)
            break
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), model=args.model,
                   endpoint='/v1/systemone', splits=list(SPLITS), seed=SEED, scenarios=list(SCENARIOS),
                   settings={k: list(v) if isinstance(v, tuple) else v for k, v in BASE.items()},
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION, call_budget=provider.budget,
                   calls_made=provider.calls, calls_refused_over_budget=provider.refused, stopped_for_quota=stopped,
                   held_out_used=False, runs=records, wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'jev_traces_{slug}.json').write_text(json.dumps(receipt, indent=2) + '\n',
                                                                     encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
