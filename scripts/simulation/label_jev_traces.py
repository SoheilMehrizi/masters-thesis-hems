"""P7.9 / H5: replay-based labels for collected Jev decision traces (researcher decision 2026-12-06).

For every consulted hour k (k <= transitions - H) of a trace episode, each outcome the
workflow could dispatch at k is replayed on the plant from the common state (recorded
prefix), followed by the episode's own recorded actions as the frozen continuation, over the
P8.14 horizon H = 3 h (counterfactual.replay_branch; finite candidates, not global optimality):
  * 'fallback': the deterministic fallback recorded for that hour (keep schedule / abstain);
  * every candidate the Twin offered at D5.
An outcome is correct if its lexicographic loss (EV shortfall, comfort, cost) has zero regret
against the best replayed outcome (tolerance 1e-9 per component, lexicographic_regret).
Choice labels follow the workflow's own routing (agent_workflow.coordinate):
  D5  candidate c          -> correct iff c has zero regret against the best OFFERED candidate
                              (the fallback is not a D5 option; fix 2026-12-06, as the study plan states);
  D1  keep_current_schedule-> fallback zero-regret;  replan -> some offered candidate zero-regret;
      diagnose             -> as replan if the SCM disposition is 'hypothesis', else as keep;
  D2  abstain              -> as keep;  query_belief -> as diagnose.
Route labels therefore assume a correct D5 choice downstream (disclosed limitation).
Cases: routine (healthy scenario or hour before onset), error_recovery (fault active and the
SCM names a supported cause), ambiguous (fault active, diagnosis abstains/unknown/confounded).

    .\\.venv\\Scripts\\python.exe scripts\\simulation\\label_jev_traces.py --workers 12

Writes reports/experiments/jev_traces_labeled.json (input of calibrate_jev_gates_v2.py).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

HORIZON = 3
KEEP = 'keep_current_schedule'


def label_episode(path):
    from hems_sim.experiments.counterfactual import contract_from_record, lexicographic_regret, replay_branch
    from hems_sim.experiments.home_runtime import RECIPES
    raw = path.read_bytes()
    data = json.loads(raw)
    run, jev, model = data['run'], {r['request_id']: r for r in data['jev']}, data['model']
    split, start, seed = run['split'], int(path.stem.split('-')[0]), int(path.stem.split('-')[1])
    scenario = path.stem.split('-', 2)[2]
    transitions, onset = 32, 16
    actions = [row['action'] for row in run['rows']]
    common = dict(start=start, seed=seed, transitions=transitions, recipe=RECIPES[scenario], onset_step=onset,
                  horizon=HORIZON, contract=contract_from_record(run['contract']), tariff_price='tou',
                  nominal_ev_capacity=float(run['ev_capacity_kwh']))
    episode_id = f'{split}:{start}:{seed}:{scenario}'
    rows, skipped = [], dict(no_fallback=0, beyond_horizon=0, unsupported=0, not_chosen=0)
    for decision in run['decisions']:
        events, k = decision.get('model_events') or [], decision['local_step']
        if not events:
            continue
        if k > transitions - HORIZON:
            skipped['beyond_horizon'] += len(events)
            continue
        if 'fallback_action' not in decision:
            skipped['no_fallback'] += len(events)
            continue
        by_id = {c['candidate_id']: c['action'] for c in decision['candidates']}
        outcomes = dict(fallback=decision['fallback_action'], **{name: by_id[name] for name in decision['offered']})
        replayed = {}
        losses = {}
        for name, action in outcomes.items():
            key = json.dumps(action, sort_keys=True)
            if key not in replayed:
                replayed[key] = replay_branch(prefix=actions[:k], alternative=action, continuation=actions[k + 1:],
                                              **common)
            losses[name] = replayed[key]
        supported = [b.loss for b in losses.values() if b.supported]
        if not supported:
            skipped['unsupported'] += len(events)
            continue
        best = min(supported)
        zero = {name for name, b in losses.items() if b.supported and lexicographic_regret(b.loss, best)[0] is None}
        keep_ok, replan_ok = 'fallback' in zero, any(name in zero for name in decision['offered'])
        offered_losses = [losses[n].loss for n in decision['offered'] if losses[n].supported]
        best_offered = min(offered_losses) if offered_losses else None
        zero_offered = {n for n in decision['offered'] if losses[n].supported
                        and lexicographic_regret(losses[n].loss, best_offered)[0] is None}
        status = (decision.get('diagnosis') or {}).get('status')
        diagnose_ok = replan_ok if status == 'hypothesis' else keep_ok
        correct = {'D1': {KEEP: keep_ok, 'replan': replan_ok, 'diagnose': diagnose_ok},
                   'D2': {'abstain': keep_ok, 'query_belief': diagnose_ok},
                   'D5': {name: name in zero_offered for name in decision['offered']}}
        case = ('routine' if scenario == 'healthy' or k < onset else
                'error_recovery' if status == 'hypothesis' else 'ambiguous')
        for event in events:
            answer = jev.get(event['request_id'])
            if event['status'] != 'chosen' or answer is None:
                skipped['not_chosen'] += 1
                continue
            choices = list(event['eligible_choices'])
            accepted = [c for c in choices if correct[event['point']].get(c)]
            label = dict(point=event['point'], accepted=accepted,
                         losses={n: list(b.loss) if b.supported else None for n, b in losses.items()})
            rows.append(dict(split=split, point=event['point'], case=case, episode_id=episode_id,
                             decision_row=start + k, local_step=k, scenario=scenario, diagnosis_status=status,
                             choice=answer['choice'], confidence=answer['confidence'],
                             probabilities=answer.get('probabilities'), candidates=choices,
                             accepted_choices=accepted, model=model,
                             trace_id=sha256(raw).hexdigest()[:16] + ':' + event['request_id'][:16],
                             label_id=sha256(json.dumps(dict(label, episode=episode_id, row=start + k), sort_keys=True).encode()).hexdigest()[:24],
                             losses=label['losses']))
    return dict(episode_id=episode_id, rows=rows, skipped=skipped)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-slug', default='typesafe-jev-1-14')
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    base = ROOT / 'outputs/jev_traces' / args.model_slug
    paths = sorted(base.glob('*/*/*.json'))
    with ProcessPoolExecutor(args.workers) as pool:
        episodes = list(pool.map(label_episode, paths))
    rows = [row for e in episodes for row in e['rows']]
    skipped = {key: sum(e['skipped'][key] for e in episodes) for key in episodes[0]['skipped']} if episodes else {}
    out = ROOT / 'reports/experiments/jev_traces_labeled.json'
    out.write_text(json.dumps(rows, indent=1) + '\n', encoding='utf-8')
    summary = {}
    for row in rows:
        s = summary.setdefault(f"{row['point']}/{row['split']}", dict(n=0, correct=0, cases={}))
        s['n'] += 1
        s['correct'] += row['choice'] in row['accepted_choices']
        s['cases'][row['case']] = s['cases'].get(row['case'], 0) + 1
    print(json.dumps(dict(episodes=len(episodes), rows=len(rows), skipped=skipped, by_point=summary), indent=1))


if __name__ == '__main__':
    main()
