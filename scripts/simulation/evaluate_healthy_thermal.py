"""Compare the healthy thermostat and adapted SAC actor on the same development home."""

import json
from functools import partial

from hems_sim.controllers.rule_based import HVAC, STORAGE, TEMPERATURE
from hems_sim.controllers.upahem import adapt
from hems_sim.experiments.rule_based import run_rule_based
from hems_sim.experiments.upahem import run_episode, train_and_evaluate
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT, configuration
from validate_upahem import preference, scripted_provider


def measure_rule(config, start, steps, seed, band):
    end = start + steps
    cfg = dict(config, simulation_start_time_step=start, simulation_end_time_step=end, random_seed=seed)
    contract = dict(version=1, occupied_band_c=band, temperature_target_c=sum(band) / 2,
                    ev_departure_step=end, ev_target_soc=0.0)
    _, trace = run_rule_based(cfg, 'healthy-thermal', contract, allowed_actions=(HVAC, STORAGE))
    obs = trace['initial_observation']
    temperature = trace['observation_names'].index(TEMPERATURE)
    hour = trace['observation_names'].index('hour')
    deviations, costs = [], []
    for row in trace['rows']:
        value = obs[0][temperature]
        rate = 0.35 if 16 <= int(obs[0][hour]) % 24 < 21 else 0.18
        deviations.append(max(band[0] - value, value - band[1], 0.0))
        costs.append(rate * max(row['net_kwh'], 0.0))
        obs = row['observation']
    return dict(import_cost=sum(costs), comfort_violation_intervals=sum(value > 0 for value in deviations),
                comfort_degree_hours=sum(deviations), meets_calibration_band=not any(deviations))


def main():
    manifest = json.loads((ROOT / 'configs/simulation/benchmark_split_candidate_v1.json').read_bytes())
    scenarios = json.loads((ROOT / 'configs/simulation/preference_drift_v1.json').read_bytes())
    band = tuple(scenarios['initial_contract']['occupied_band_c'])
    roster = split_roster(manifest)
    config = configuration()
    steps = manifest['transitions']
    groups = {row['split']: row for row in manifest['groups'] if row['split'] in ('fit', 'calibration', 'development')}
    results = []
    for seed in manifest['seeds']:
        for role, group in groups.items():
            assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
            for step in range(group['start'], group['start'] + steps + 1):
                split_access(roster, role, assignment, step)
        trainer = partial(train_and_evaluate, config, groups['fit']['start'], groups['calibration']['start'],
                          steps, seed, band=band)
        selected, fitted, rounds = adapt(scripted_provider,
                                         lambda candidate, prior: trainer(candidate, warm_start=prior),
                                         preference(band))
        digest = fitted.actor_digest()
        start = groups['development']['start']
        sac = run_episode(config, start, steps, seed, fitted, training=False)
        assert fitted.actor_digest() == digest
        rule = measure_rule(config, start, steps, seed, band)
        for metrics in (rule, sac):
            metrics['all_intervals_within_band'] = metrics.pop('meets_calibration_band')
        results.append(dict(seed=seed, selected=selected, actor_sha256=digest, rule_based=rule,
                            upahem_scripted=sac, calibration_rounds=rounds))
        print(seed, 'rule', rule, 'SAC', sac, flush=True)
    report = dict(status='PASS', scope='healthy summer HVAC/battery with declared full-window comfort contract',
                  citylearn_commit=config['expected_commit'], band=band, fit_episodes_per_candidate=1,
                  scored_intervals=len(results) * steps * 2,
                  window_starts={role: group['start'] for role, group in groups.items()}, results=results)
    (ROOT / 'reports/setup/healthy_thermal_evaluation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
