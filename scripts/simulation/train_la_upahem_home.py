"""Train the LA-UPAHEM actors used by the whole-home 'la_upahem' adapter (approved 2026-12-04).

Algorithm 1 of Du et al. (2026), with the paper's budget by default: 5 rounds x 5
candidates, 90 training episodes per candidate; generation, analysis and search roles;
actor warm start from the selected candidate of the previous round. Training uses FIT
windows (cycled), candidate scoring uses CALIBRATION windows; development and test are
never run. For each house two actors are trained: the original confirmed band
(22.5-23.5 C) and the revised band of the preference-change scenario (24.5-25.5 C),
the latter warm-started from the former, as the paper adapts to a new preference.

Roles are answered by the scripted provider of the P3 adaptation (default) or by a live
model (--model, needs --confirm-live; this spends API calls).

    python scripts/simulation/train_la_upahem_home.py --workers 10
    python scripts/simulation/train_la_upahem_home.py --rounds 2 --candidates 2 --episodes 8   # quick check
Writes outputs/la_upahem/<house>/<band>.pt and configs/simulation/la_upahem_actors_v1.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

ORIGINAL, REVISED = (22.5, 23.5), (24.5, 25.5)
STEPS = 32
SEED = 2022


def scripted(prompt, message):
    """P3 fixture generalised to N candidates: comfort weight rises with each round."""
    from hems_sim.controllers.direct_llm import ModelReply
    role = prompt.split('.')[0].removeprefix('Role: ')
    data = json.loads(message)
    if role == 'generation':
        count, round_ = data['count'], len(data['recent_rounds'])
        reply = dict(candidates=[dict(cost_weight=round(max(.02, .8 - .15 * round_ - .1 * i), 4),
                                      comfort_weight=round(1 - max(.02, .8 - .15 * round_ - .1 * i), 4),
                                      feature=data['features'][i % len(data['features'])]) for i in range(count)])
        seen, unique = set(), []
        for c in reply['candidates']:  # keep candidates distinct
            while (c['cost_weight'], c['feature']) in seen:
                c['cost_weight'] = round(c['cost_weight'] / 2, 4)
                c['comfort_weight'] = round(1 - c['cost_weight'], 4)
            seen.add((c['cost_weight'], c['feature']))
            unique.append(c)
        reply['candidates'] = unique
    elif role == 'analysis':
        reply = dict(feedback='Increase the comfort weight and preserve the band.')
    else:
        reply = dict(selected=min(data['candidates'], key=lambda k: (data['candidates'][k]['metrics']['comfort_degree_hours'],
                                                                     data['candidates'][k]['metrics']['import_cost'], k)))
    return ModelReply(json.dumps(reply), 'scripted-fixture')


def train_house(job):
    import numpy as np
    import random
    import torch
    from hems_sim.controllers.upahem import adapt
    from hems_sim.experiments.upahem import FittedPolicy, make_agent, run_episode
    from hems_sim.simulation.buildings import building_context, REFERENCE_BUILDING
    from hems_sim.simulation.environment import configuration
    building, args = job
    house = building_context(building)
    config = dict(configuration(), **house['config_overrides'])
    from hems_sim.twins.reference import ReferenceTwin
    battery = ReferenceTwin(house['twin_manifest']).nominal_parameters()['stationary_battery']
    sizes = dict(battery_kwh=battery['capacity'], battery_kw=battery['nominal_power'])
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    fit, calibration = split['physical_group_starts']['fit'], split['physical_group_starts']['calibration']
    provider = scripted
    if args['model']:
        from hems_sim.controllers.chat_endpoint import ChatEndpoint
        from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key
        settings = load_gapgpt_settings()
        provider = ChatEndpoint(settings.base_url, args['model'], api_key=load_project_model_key(),
                                protocol=settings.protocol)

    def trainer(candidate, warm_start, band):
        torch.manual_seed(SEED)
        torch.set_num_threads(1)
        np.random.seed(SEED)
        random.seed(SEED)
        agent = make_agent(SEED, STEPS)
        if warm_start is not None:
            agent.policy_net[0].load_state_dict(warm_start.agent.policy_net[0].state_dict())
        policy = FittedPolicy(candidate, band, agent)
        for episode in range(args['episodes']):
            run_episode(config, fit[episode % len(fit)], STEPS, SEED, policy, training=True, **sizes)
        scores = [run_episode(config, start, STEPS, SEED, policy, training=False, **sizes) for start in calibration]
        metrics = dict(import_cost=float(np.mean([m['import_cost'] for m in scores])),
                       comfort_degree_hours=float(np.mean([m['comfort_degree_hours'] for m in scores])),
                       comfort_violation_intervals=int(sum(m['comfort_violation_intervals'] for m in scores)),
                       meets_calibration_band=all(m['meets_calibration_band'] for m in scores),
                       trained_actor_sha256=policy.actor_digest())
        return metrics, policy

    def preference(band):
        return f'Keep indoor temperature between {band[0]} and {band[1]} °C. Minimize electricity import cost.'

    key = house['building'] if building else REFERENCE_BUILDING
    folder = ROOT / 'outputs/la_upahem' / key
    folder.mkdir(parents=True, exist_ok=True)
    entries, previous = {}, None
    for name, band in (('original', ORIGINAL), ('revised', REVISED)):
        selected, policy, memory = adapt(provider, lambda c, w, band=band: trainer(c, w, band), preference(band),
                                         rounds=args['rounds'], candidate_count=args['candidates'],
                                         initial_policy=previous)
        agent = policy.agent
        normalization = {k: v for k, v in vars(agent).items()
                         if k.startswith(('norm', 'r_norm')) or k == 'normalized'}
        path = folder / f'{name}.pt'
        torch.save(dict(policy_state=agent.policy_net[0].state_dict(), normalization=normalization,
                        candidate=dict(cost_weight=policy.candidate.cost_weight,
                                       comfort_weight=policy.candidate.comfort_weight,
                                       feature=policy.candidate.feature), band=list(band)), path)
        # The reloaded actor must reproduce the trained actor's choices exactly.
        from hems_sim.controllers.whole_home_baselines import load_upahem_actor
        reloaded, _ = load_upahem_actor(path, SEED, STEPS)
        probe = [[23., 10., .5, .18, 0.]]
        assert np.allclose(agent.predict(probe, deterministic=True), reloaded.agent.predict(probe, deterministic=True))
        winner = next(r['candidates'][selected]['metrics'] for r in memory if selected in r['candidates'])
        entries[name] = dict(band=list(band), path=str(path.relative_to(ROOT)).replace('\\', '/'),
                             sha256=sha256(path.read_bytes()).hexdigest(), selected=selected,
                             calibration_metrics=winner, rounds=args['rounds'], candidates=args['candidates'],
                             episodes_per_candidate=args['episodes'], roles='live:' + args['model'] if args['model']
                             else 'scripted-fixture')
        previous = policy
    return key, entries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--candidates', type=int, default=5)
    parser.add_argument('--episodes', type=int, default=90)
    parser.add_argument('--model', help='live model ID for the generation/analysis/search roles')
    parser.add_argument('--confirm-live', action='store_true')
    args = parser.parse_args()
    if args.model and not args.confirm_live:
        raise SystemExit('Refusing to call the live model without --confirm-live')
    houses = [None] + [h['building'] for h in json.loads(
        (ROOT / 'configs/simulation/building_set_v1.json').read_text())['houses']
        if h['role'] == 'development' and not h['building'].endswith('102040')]
    options = dict(rounds=args.rounds, candidates=args.candidates, episodes=args.episodes, model=args.model)
    with ProcessPoolExecutor(args.workers) as pool:
        results = dict(pool.map(train_house, [(h, options) for h in houses]))
    record = dict(version='la_upahem_actors_v1', paper='Du et al. 2026, Applied Energy 415, 127976',
                  held_out_used=False, development_used=False, houses=results)
    (ROOT / 'configs/simulation/la_upahem_actors_v1.json').write_text(json.dumps(record, indent=1) + '\n',
                                                                     encoding='utf-8')
    print({k: {n: e['calibration_metrics']['comfort_degree_hours'] for n, e in v.items()} for k, v in results.items()})


if __name__ == '__main__':
    main()
