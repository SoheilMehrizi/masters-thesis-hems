"""Verify the P3.1 controller on development fixtures and save replay evidence."""

import hashlib
import json
from dataclasses import asdict

from hems_sim.controllers.rule_based import (
    CHARGER, CONNECTED, EV_SOC, HVAC, HVAC_GAIN_PER_C, METHOD_ID, OUTDOOR, OUTDOOR_GAIN_PER_C,
    STORAGE, TEMPERATURE, decide,
)
from hems_sim.experiments.rule_based import HVAC_WARMUP_STEPS, run_rule_based
from hems_sim.simulation.benchmark_scoring import score_outcome
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.preference_drift import score_trace


def check_decisions(contract):
    step = contract['ev_departure_step'] - 1
    observation = {TEMPERATURE: 0.0, CONNECTED: 1.0, EV_SOC: 0.3}
    allowed = (HVAC, CHARGER, STORAGE)
    assert decide(step, observation, contract, allowed_actions=allowed) == {
        HVAC: 1.0, CHARGER: 1.0, STORAGE: 0.0}
    assert decide(step, {**observation, TEMPERATURE: 50.0}, contract, allowed_actions=allowed)[HVAC] == -1.0
    assert decide(step, {**observation, TEMPERATURE: contract['temperature_target_c']}, contract,
                  allowed_actions=allowed)[HVAC] == 0.0
    assert decide(step, {**observation, TEMPERATURE: contract['occupied_band_c'][1], OUTDOOR: 0.0}, contract,
                  allowed_actions=allowed)[HVAC] == 0.0
    assert decide(step + 1, observation, contract, allowed_actions=allowed)[CHARGER] == 0.0
    assert decide(step, {**observation, EV_SOC: contract['ev_target_soc']}, contract,
                  allowed_actions=allowed)[CHARGER] == 0.0
    assert not any(decide(step, observation, contract, allowed_actions=()).values())
    assert not any(decide(step, {CONNECTED: 1.0}, contract, allowed_actions=allowed).values())
    assert decide(step, {**observation, CONNECTED: 0.0}, contract, allowed_actions=allowed)[CHARGER] == 0.0
    try:
        decide(step, {**observation, 'true_events': 1}, contract, allowed_actions=allowed)
    except ValueError:
        pass
    else:
        raise AssertionError('Policy accepted an evaluator-only field')


def exercise(config, healthy, preferences, episode_id, base, *, event=None, mode=None, fault=None):
    start = base['start']
    end = start + healthy['transitions']
    cfg = dict(config, random_seed=healthy['seed'], simulation_start_time_step=start,
               simulation_end_time_step=end)
    initial = dict(preferences['initial_contract'])
    initial['ev_departure_step'] = start + (
        fault.get('departure', initial['ev_departure_step']) if fault else initial['ev_departure_step'])

    def inject_fault(step, building, charger):
        if fault and step == fault['handover']:
            inject(building, charger, 'heating' if mode == 'reactive' else 'ev_power', fault['fault_factor'], step)

    result, trace = run_rule_based(cfg, episode_id, initial, event, before_step=inject_fault)
    if episode_id == 'healthy-winter':
        assert (result, trace) == run_rule_based(cfg, episode_id, initial)
    assert all(row['commands'][HVAC] == 0 for row in result.plan[:HVAC_WARMUP_STEPS])
    assert all(row['commands'][STORAGE] == 0 for row in result.plan)
    assert all(abs(row['battery_kwh']) < 1e-6 for row in trace['rows'])
    assert all(action['commands'][CHARGER] == 0 for action, row in zip(result.plan, trace['rows'], strict=True)
               if not row['connected'])
    if event:
        index = event['confirmation']['step'] - start
        assert result.plan[index - 1]['preference_version'] == initial['version']
        assert result.plan[index]['preference_version'] == event['confirmation']['version']
    scores = score_trace(trace, initial, event)
    departure, = scores['departures']
    assert all(row['commands'][CHARGER] == 0 for row in result.plan if row['step'] >= departure['step'])
    assert departure['status'] == ('missed' if episode_id == 'earlier-ev-deadline' else 'met')
    outcome = None
    if fault:
        outcome = score_outcome(
            scores, mode=mode, handover=start+fault['handover'], deadline=departure['step'],
            latest_start=start+fault['latest_start'] if mode == 'reactive' else None,
            verification_steps=fault.get('verification_steps'), authority_ok=True, safety_ok=True,
            original_contract_retained=True,
        )
    canonical = json.dumps(dict(result=asdict(result), trace=trace), sort_keys=True, allow_nan=False).encode()
    result_dir = ROOT / 'outputs/benchmark/p3-rule-based-v1'
    result_dir.mkdir(parents=True, exist_ok=True)
    (result_dir / f'{episode_id}.json').write_bytes(canonical)
    violations = [row['violation_c'] for row in scores['temperature'] if row['violation_c'] > 0]
    print(episode_id, departure['status'], f'{len(violations)} comfort violations', outcome, flush=True)
    return dict(episode_id=episode_id, start=start, end=end, departure=departure,
                occupied_violation_intervals=len(violations), occupied_violation_degree_hours=sum(violations),
                net_kwh=sum(row['net_kwh'] for row in trace['rows']), outcome=outcome,
                replay_exact=True if episode_id == 'healthy-winter' else None,
                run_sha256=hashlib.sha256(canonical).hexdigest())


def main():
    files = [ROOT / 'configs/simulation' / name for name in (
        'healthy_reference_v1.json', 'preference_drift_v1.json', 'cohort_fixture_v1.json', 'simulator.json')]
    healthy, preferences, cohorts = [json.loads(path.read_bytes()) for path in files[:3]]
    assert healthy['seed'] == cohorts['seed']
    check_decisions(preferences['initial_contract'])
    config = configuration()
    cases = {case['id']: case for case in healthy['cases']}
    results = [exercise(config, healthy, preferences, name, case) for name, case in cases.items()]
    winter = cases[preferences['reference_case']]
    results.extend(exercise(config, healthy, preferences, event['id'], winter, event=event)
                   for event in preferences['cases'])
    for mode in ('reactive', 'prevention'):
        fault = cohorts[mode]
        results.append(exercise(config, healthy, preferences, fault['id'], cases[fault['reference']],
                                mode=mode, fault=fault))
    report = dict(status='PASS', method_id=METHOD_ID, seed=healthy['seed'], hvac_gain_per_c=HVAC_GAIN_PER_C,
                  outdoor_gain_per_c=OUTDOOR_GAIN_PER_C,
                  citylearn_commit=config['expected_commit'], hvac_warmup_steps=HVAC_WARMUP_STEPS,
                  input_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
                  results=results)
    path = ROOT / 'reports/setup/rule_based_validation.json'
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
