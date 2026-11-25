"""Verify the adapted LA-UPAHEM loop on separated CityLearn windows."""

import argparse
import json
from functools import partial

from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.upahem import METHOD_ID, adapt
from hems_sim.experiments.upahem import run_episode, train_and_evaluate
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT, configuration


def preference(band):
    return f'Keep indoor temperature between {band[0]} and {band[1]} °C for this window. Minimize import cost.'


def scripted_provider(prompt, message):
    role = prompt.split('.')[0].removeprefix('Role: ')
    data = json.loads(message)
    if role == 'generation':
        prior = data['recent_rounds']
        if prior:
            assert prior[0]['feedback'] and prior[0]['selected']
        weights = (0.3, 0.05) if prior else (0.75, 0.25)
        reply = dict(candidates=[dict(cost_weight=weight, comfort_weight=1 - weight, feature=feature)
                                 for weight, feature in zip(weights, data['features'], strict=True)])
    elif role == 'analysis':
        reply = dict(feedback='Increase the comfort weight and preserve the band.')
    else:
        assert role == 'search'
        def rank(key):
            metrics = data['candidates'][key]['metrics']
            return (metrics['comfort_degree_hours'], metrics['import_cost'], key)
        reply = dict(selected=min(data['candidates'], key=rank))
    return ModelReply(json.dumps(reply), 'scripted-fixture')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fit-episodes', type=int, default=1, help='Fit episodes per candidate')
    parser.add_argument('--diagnose-revised-band', action='store_true',
                        help='Replay fixed actors on the revised band with HVAC diagnostics')
    args = parser.parse_args()
    if args.fit_episodes < 1:
        parser.error('--fit-episodes must be positive')
    path = ROOT / 'configs/simulation/benchmark_split_candidate_v1.json'
    manifest = json.loads(path.read_bytes())
    roster = split_roster(manifest)
    steps = manifest['transitions']
    seed = manifest['seeds'][0]
    starts = {}
    roles = ('fit', 'calibration', 'development') if args.diagnose_revised_band else ('fit', 'calibration')
    for role in roles:
        group, = [group for group in manifest['groups'] if group['split'] == role]
        assigned = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
        for row in range(group['start'], group['start'] + steps + 1):
            split_access(roster, role, assigned, row)
        starts[role] = group['start']

    calls = []

    def provider(prompt, message):
        role = prompt.split('.')[0].removeprefix('Role: ')
        calls.append(role)
        return scripted_provider(prompt, message)

    config = configuration()
    scenarios = json.loads((ROOT / 'configs/simulation/preference_drift_v1.json').read_bytes())
    updated, = [case for case in scenarios['cases'] if case['id'] == 'occupied-temperature-update']
    original_band = tuple(scenarios['initial_contract']['occupied_band_c'])
    revised_band = tuple(updated['changes']['occupied_band_c'])
    trainer = partial(train_and_evaluate, config, starts['fit'], starts['calibration'], steps, seed,
                      fit_episodes=args.fit_episodes)

    def optimize(band, initial_policy=None):
        begin = len(calls)
        selected, policy, memory = adapt(
            provider, lambda candidate, actor: trainer(candidate, band=band, warm_start=actor),
            preference(band), initial_policy=initial_policy)
        assert calls[begin:] == ['generation', 'analysis', 'search'] * 2 + ['search']
        first, second = memory
        parent = first['candidates'][first['selected']]['metrics']['trained_actor_sha256']
        assert all(item['metrics']['initial_actor_sha256'] == parent for item in second['candidates'].values())
        if initial_policy is not None:
            parent = initial_policy.actor_digest()
            assert all(item['metrics']['initial_actor_sha256'] == parent for item in first['candidates'].values())
        winner, = [round_['candidates'][selected]['metrics'] for round_ in memory if selected in round_['candidates']]
        return policy, dict(band=band, selected=selected, metrics=winner, rounds=memory)

    old_policy, original = optimize(original_band)
    old_digest = old_policy.actor_digest()
    frozen = run_episode(config, starts['calibration'], steps, seed, old_policy, training=False,
                         active_band=revised_band)
    revised_policy, revised = optimize(revised_band, initial_policy=old_policy)
    assert old_policy.actor_digest() == old_digest
    report = dict(method=METHOD_ID, status='PASS', model='scripted-fixture', role_calls=calls, window_starts=starts,
                  seed=seed, fit_episodes_per_candidate=args.fit_episodes,
                  interval_count=steps * (8 * args.fit_episodes + 9), preference_event=updated['id'],
                  update_applies_at_episode_reset=True, original=original, revised=revised,
                  frozen_policy_under_revised_band=frozen)
    if args.diagnose_revised_band:
        from evaluate_healthy_thermal import measure_rule

        actor_ids = (old_policy.actor_digest(), revised_policy.actor_digest())
        diagnostics = {}
        for role in ('calibration', 'development'):
            start = starts[role]
            diagnostics[role] = {
                'incumbent': run_episode(config, start, steps, seed, old_policy, training=False,
                                         active_band=revised_band, diagnose_hvac=True),
                'retrained': run_episode(config, start, steps, seed, revised_policy, training=False, diagnose_hvac=True),
                'retrained_with_thermostat_fallback': run_episode(
                    config, start, steps, seed, revised_policy, training=False, diagnose_hvac=True,
                    thermostat_fallback=True),
                'thermostat': measure_rule(config, start, steps, seed, revised_band),
            }
        assert (old_policy.actor_digest(), revised_policy.actor_digest()) == actor_ids
        assert diagnostics['calibration']['incumbent']['comfort_degree_hours'] == frozen['comfort_degree_hours']
        assert diagnostics['calibration']['retrained']['comfort_degree_hours'] == revised['metrics']['comfort_degree_hours']
        spring = diagnostics['calibration']
        trial_selection = ('retrained' if spring['retrained']['comfort_degree_hours']
                           < spring['incumbent']['comfort_degree_hours'] else 'incumbent')
        report.update(revised_band_diagnostics=diagnostics, held_out_used=False,
                      trial_retention=dict(selected_on_calibration=trial_selection,
                                           development=diagnostics['development'][trial_selection]))
        for role, results in diagnostics.items():
            print(role, results, flush=True)
        name = f'upahem_revised_band_fit{args.fit_episodes}_diagnostics.json'
    else:
        name = ('upahem_development_validation.json' if args.fit_episodes == 1
                else f'upahem_development_fit{args.fit_episodes}_validation.json')
    (ROOT / 'reports/setup' / name).write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print('PASS trained eight SAC candidates with verified actor warm starts', flush=True)
    print('revised-band degree-hours: frozen', frozen['comfort_degree_hours'],
          'adapted', revised['metrics']['comfort_degree_hours'], flush=True)


if __name__ == '__main__':
    main()
