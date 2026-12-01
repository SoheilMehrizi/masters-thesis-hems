"""Finite-candidate replay regret and omission-based avoidability (P8.14), development windows only.

For each assessed decision hour k after onset of a full-workflow episode:
  * every candidate plan the planner offered at k is replayed on the plant from
    the common state (recorded prefix), followed by the method's own recorded
    actions as the frozen continuation, over a horizon of H hours;
  * the omission branch repeats the previous hour's action at k ("no new
    intervention"). An executed action that CHANGED the command is labelled
    avoidable when the omission branch still meets every requirement over the
    horizon; otherwise necessary. Branches the plant rejects are unassessable.
Horizon H is a development parameter (--horizon), to be frozen in the P8 manifest.
Writes reports/experiments/counterfactual_replay.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402

SCENARIOS = ('heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge', 'battery_efficiency',
             'cooling_and_battery', 'heating_capacity_065', 'cooling_capacity_035')


def assess(job):
    from hems_sim.experiments.counterfactual import (contract_from_record, lexicographic_regret,
                                                     meets_requirements, replay_branch)
    from hems_sim.experiments.home_runtime import RECIPES, run_home
    start, scenario, horizon = job
    run = run_home(split='development', start=start, seed=2022, scenario=scenario, method='full', transitions=32,
                   tariff='tou')
    actions = [row['action'] for row in run['rows']]
    decisions = {d['local_step']: d for d in run['decisions']}
    contract = contract_from_record(run['contract'])
    common = dict(start=start, seed=2022, transitions=32, recipe=RECIPES[scenario], onset_step=16, horizon=horizon,
                  contract=contract, tariff_price='tou', nominal_ev_capacity=40.)
    results = []
    for k in range(16, 32 - horizon + 1):
        decision = decisions.get(k)
        if not decision or not decision['candidates']:
            continue
        prefix, continuation = actions[:k], actions[k + 1:]
        branches = {}
        for candidate in decision['candidates']:
            key = json.dumps(candidate['action'], sort_keys=True)
            if key not in branches:
                branches[key] = replay_branch(prefix=prefix, alternative=candidate['action'],
                                              continuation=continuation, **common)
        executed = replay_branch(prefix=prefix, alternative=actions[k], continuation=continuation, **common)
        omission = replay_branch(prefix=prefix, alternative=actions[k - 1], continuation=continuation, **common)
        supported = [b.loss for b in branches.values() if b.supported] + ([executed.loss] if executed.supported else [])
        record = dict(local=k, candidates=len(branches), executed=list(executed.loss), assessable=executed.supported)
        if executed.supported and supported:
            best = min(supported)
            component, value = lexicographic_regret(executed.loss, best)
            record.update(best=list(best), regret_component=component, regret=value)
        changed = actions[k] != actions[k - 1]
        record['changed_command'] = changed
        if changed:
            record['omission_assessable'] = omission.supported
            if omission.supported:
                record['avoidable'] = meets_requirements(omission.loss)
        results.append(record)
    return dict(start=start, scenario=scenario, horizon=horizon, hours=results)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--horizon', type=int, default=3)
    args = parser.parse_args()
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    jobs = [(start, scenario, args.horizon) for start in split['physical_group_starts']['development']
            for scenario in SCENARIOS]
    with ProcessPoolExecutor(2) as pool:
        episodes = list(pool.map(assess, jobs))
    hours = [h for e in episodes for h in e['hours']]
    assessable = [h for h in hours if h.get('assessable')]
    regrets = [h for h in assessable if 'regret' in h]
    changed = [h for h in hours if h['changed_command']]
    omission = [h for h in changed if h.get('omission_assessable')]
    summary = dict(
        horizon_hours=args.horizon, episodes=len(episodes), decision_hours=len(hours),
        assessable_fraction=len(assessable) / len(hours) if hours else None,
        zero_regret_share=sum(h['regret'] <= 1e-9 for h in regrets) / len(regrets) if regrets else None,
        regret_by_component={str(c): sum(1 for h in regrets if h['regret_component'] == c)
                             for c in (None, 0, 1, 2)},
        mean_cost_regret_when_cost_component=(
            sum(h['regret'] for h in regrets if h['regret_component'] == 2)
            / max(1, sum(1 for h in regrets if h['regret_component'] == 2))),
        changed_commands=len(changed), omission_assessable=len(omission),
        avoidable_rate=(sum(h['avoidable'] for h in omission) / len(omission)) if omission else None,
        scope='full workflow (v3), development windows, seed 2022, plant replay; finite-candidate regret, '
              'not global optimality')
    (ROOT / 'reports/experiments').mkdir(parents=True, exist_ok=True)
    (ROOT / 'reports/experiments/counterfactual_replay.json').write_text(
        json.dumps(dict(summary=summary, episodes=episodes), indent=1) + '\n')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
