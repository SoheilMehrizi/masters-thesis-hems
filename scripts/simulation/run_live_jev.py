"""P7.9 / H5 step 4: live development comparison of Jev delegation modes (2026-12-06).

Full workflow, hierarchical topology, decision points D1 and D5, on the SAME seeded 40-episode
sample of handover_cohort_v3 (clean, reference house, development windows) as the live H1
replication. The LLM-only arm is the live H1 'full' arm (run_live_h1.py). Here one decision point
is delegated to Jev and the other stays with the live LLM:
  --jev-point D5 : Jev answers D5. With the frozen gate (configs/simulation/jev_gates_v1.json,
                   D5 minimum confidence 0.0) Cascade and Replace coincide at D5.
  --jev-point D1 : Jev Replace at D1 (D1 has no gate, so its Cascade equals LLM-only).
Runs are saved per episode and resumed; the study stops (and discards the episode) on an
exhausted quota or call budget (researcher instruction 2026-12-06).

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\run_live_jev.py --confirm-live --jev-point D5
Receipt: reports/setup/live_jev_<point>_<llm-slug>.json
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
from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
from hems_sim.experiments.home_runtime import run_home

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from run_live_h1 import BASE, COHORT, BudgetedProvider, QuotaGuard, sample  # noqa: E402

JEV_MODEL = 'typesafe/jev-1.14'
GATES = ROOT / 'configs/simulation/jev_gates_v1.json'


class PointRouter:
    """Sends each workflow consultation to Jev or the LLM by decision point."""

    def __init__(self, jev, llm, jev_points, minimum_confidence, jev_endpoint):
        self.jev, self.llm, self.points = jev, llm, set(jev_points)
        self.minimum, self.jev_endpoint = minimum_confidence, jev_endpoint
        self.routed = []

    def __call__(self, system_prompt, user_message):
        point = json.loads(user_message)['point']
        if point in self.points:
            before = len(self.jev_endpoint.records)
            reply = self.jev(system_prompt, user_message)
            record = self.jev_endpoint.records[before] if len(self.jev_endpoint.records) > before else {}
            if self.minimum is None or (record.get('confidence') or 0.) >= self.minimum:
                self.routed.append((point, 'jev'))
                return reply
            self.routed.append((point, 'jev_deferred'))
        else:
            self.routed.append((point, 'llm'))
        return self.llm(system_prompt, user_message)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--model', default='gpt-6-luna', help='LLM for the points not delegated')
    parser.add_argument('--jev-point', choices=('D1', 'D5'), required=True)
    parser.add_argument('--episodes', type=int, default=40)
    parser.add_argument('--budget', type=int, help='call cap over both providers (default 40 per episode)')
    args = parser.parse_args()
    if not args.confirm_live:
        raise SystemExit('Refusing to call the live models without --confirm-live')
    key = load_project_model_key()
    if not key:
        raise SystemExit('Set HEMS_LLM_API_KEY in the project .env file')
    settings = load_gapgpt_settings()
    gates = json.loads(GATES.read_text())
    gate = gates['gates'][args.jev_point]
    minimum = gate['minimum_confidence'] if gate['status'] == 'gate' else None  # None = Replace
    connectivity = ROOT / 'reports/setup/model_connectivity.json'
    known = {m['model']: m['usable_protocol'] for m in json.loads(connectivity.read_text())['models']} \
        if connectivity.exists() else {}
    protocol = known.get(args.model) or settings.protocol
    jev_endpoint = JevEndpoint(settings.base_url, JEV_MODEL, api_key=key)
    llm_guard = QuotaGuard(ChatEndpoint(settings.base_url, args.model, api_key=key, protocol=protocol))
    jev_guard = QuotaGuard(jev_endpoint)
    router = PointRouter(jev_guard, llm_guard, (args.jev_point,), minimum, jev_endpoint)
    provider = BudgetedProvider(router, args.budget or 40 * args.episodes)
    slug = ''.join(c if c.isalnum() else '-' for c in args.model)
    variant = f'jev-{args.jev_point}'
    output = ROOT / 'outputs/live_jev' / slug / WORKFLOW_PROMPT_VERSION / 'handover_cohort_v3' / variant
    output.mkdir(parents=True, exist_ok=True)
    cohort = [e for e in json.loads(COHORT.read_text())['entries']
              if e.get('building') is None and e['condition'] == 'clean']
    records, stopped = [], None
    for item in sample(cohort, args.episodes):
        handover = dict(step=item['step'], actions=item['actions'], state_digest=item['state_digest'],
                        source='handover_cohort_v3')
        path = output / f"{item['start']}-{item['seed']}-{item['scenario']}-full.json"
        record = dict(start=item['start'], seed=item['seed'], scenario=item['scenario'], arm='full', variant=variant,
                      path=str(path.relative_to(ROOT)))
        if path.exists():
            record.update(status='completed', resumed=True, sha256=sha256(path.read_bytes()).hexdigest())
        else:
            calls_before, refused_before, jev_before = provider.calls, provider.refused, len(jev_endpoint.records)
            routed_before = len(router.routed)
            try:
                run = run_home(start=item['start'], seed=item['seed'], scenario=item['scenario'], method='full',
                               handover=handover, model_provider=provider, topology='hierarchical',
                               decision_points=('D1', 'D5'), **BASE)
                exhausted = llm_guard.exhausted or jev_guard.exhausted
                if exhausted or provider.refused > refused_before:
                    stopped = exhausted or 'call budget exhausted'
                    record.update(status='stopped', detail=stopped)
                else:
                    run['jev_delegation'] = dict(point=args.jev_point, minimum_confidence=minimum,
                                                 gate_version=gates['version'],
                                                 jev_answers=jev_endpoint.records[jev_before:],
                                                 routing=router.routed[routed_before:])
                    path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    events = run['coordination']['events']
                    record.update(status='completed', sha256=sha256(path.read_bytes()).hexdigest(),
                                  calls=provider.calls - calls_before,
                                  event_statuses={s: sum(e.get('status') == s for e in events)
                                                  for s in {e.get('status') for e in events}})
            except Exception as error:  # retained in the denominator
                record.update(status='failed',
                              error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
                              traceback=traceback.format_exc().replace(key, '[REDACTED]'))
        records.append(record)
        print(item['scenario'], item['start'], item['seed'], variant, record['status'], f'calls={provider.calls}',
              flush=True)
        if stopped:
            print('STOPPED:', stopped, flush=True)
            break
    receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), llm=args.model, jev=JEV_MODEL,
                   jev_point=args.jev_point, minimum_confidence=minimum, gate_version=gates['version'],
                   cohort='handover_cohort_v3', topology='hierarchical', decision_points=['D1', 'D5'],
                   episodes=args.episodes, call_budget=provider.budget, calls_made=provider.calls,
                   calls_refused_over_budget=provider.refused, stopped=stopped, held_out_used=False,
                   llm_only_arm=f'outputs/live_h1/{slug}/{WORKFLOW_PROMPT_VERSION}/handover_cohort_v3/hierarchical',
                   workflow_prompt_version=WORKFLOW_PROMPT_VERSION, runs=records,
                   wall_seconds=time.monotonic() - started)
    (ROOT / 'reports/setup' / f'live_jev_{args.jev_point}_{slug}.json').write_text(
        json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print('calls made:', provider.calls, 'refused:', provider.refused)


if __name__ == '__main__':
    main()
