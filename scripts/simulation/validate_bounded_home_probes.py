"""Matched simulation-only probes with unchanged confirmed home requirements."""
from dataclasses import asdict, replace
import json
from math import isclose

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.controllers.home_planning import thermal_actions, admit
from hems_sim.controllers.rule_based import HVAC, STORAGE, CHARGER
from hems_sim.diagnosis.bounded_home_probe import admit_probe, evaluate_test
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home
from hems_sim.simulation.degradation import inject
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.recurrent import RecurrentThermalTwin
from hems_sim.twins.home import HomeTwin, HomeAction, HomeHypothesis

POLICY = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())['probe_policy']


def branch(start, device, *, active, degraded=False, authority=frozenset({'hvac', 'battery', 'ev'}),
           used_probes=0, cancelled=False):
    env = make_environment(dict(configuration(), simulation_start_time_step=start, simulation_end_time_step=start + 20))
    try:
        observations, _ = env.reset(seed=2022)
        thermal = RecurrentThermalTwin(ReferenceTwin(), start)
        twin = HomeTwin(thermal)
        contract = HomeContract(ev_deadlines=(31,))
        opening = observe_home(env, observations, start=start)

        def command(action):
            values = {HVAC: action.hvac, STORAGE: action.battery, CHARGER: action.ev}
            native = [values[name] for name in env.action_names[0]]
            assert env.action_space[0].contains(np.asarray(native, dtype=env.action_space[0].dtype))
            return [native]

        for local in range(17):
            options = thermal_actions(twin, opening, contract, HomeHypothesis()) if local >= 14 else {}
            hvac = min(options, key=lambda value: (abs(options[value] - 23.), abs(value))) if options else 0.
            observations, _, _, _, _ = env.step(command(HomeAction(hvac, .05, 0.)))
            settled = observe_home(env, observations, start=start)
            thermal.assimilate(opening, settled)
            opening = settled
        options = thermal_actions(twin, opening, contract, HomeHypothesis())
        hvac = min(options, key=lambda value: (abs(options[value] - 23.), abs(value)))
        baseline = HomeAction(hvac, 0., .5 if opening.ev_connected else 0.)
        delta = POLICY['maximum_normalized_command_change'][device]
        proposal = replace(baseline, **{device: getattr(baseline, device) + delta})
        hypothesis = {'hvac': HomeHypothesis('heating-half', heating_scale=.5),
                      'battery': HomeHypothesis('efficiency-loss', battery_efficiency_scale=.8),
                      'ev': HomeHypothesis('ev-half', ev_power_scale=.5)}[device]
        action = proposal if active else baseline
        predictions = [twin.predict(opening, action, model, pv_kwh=0., load_kwh=0.)
                       for model in (HomeHypothesis(), hypothesis)]
        energy = opening.ev_soc * twin.nominal['ev_battery']['capacity']
        minimum = energy + max(0., contract.ev_target_soc * twin.nominal['ev_battery']['capacity'] - energy) / 14
        context = dict(allowed_actions=authority, ev_minimum_kwh=minimum)
        reason = admit_probe(opening, baseline, proposal, predictions, contract, twin.nominal, policy=POLICY,
                             used_probes=used_probes, isolated_simulation=True, cancelled=cancelled, **context) if active else next(
            (reason for prediction in predictions if (reason := admit(opening, action, prediction, contract, twin.nominal, **context))), '')
        if reason:
            return dict(status='rejected', reason=reason, probe_transitions=0, opening=asdict(opening))
        if degraded:
            building, = env.buildings
            charger, = building.electric_vehicle_chargers
            mechanism, factor = {'hvac': ('heating', .5), 'battery': ('battery_efficiency', .8), 'ev': ('ev_power', .5)}[device]
            inject(building, charger, mechanism, factor, 17)
        observations, _, done, truncated, _ = env.step(command(action))
        assert not done and not truncated
        settled = observe_home(env, observations, start=start)
        assert settled.step == opening.step + 1
        assert contract.comfort_loss(settled.temperature_c) <= 1e-4
        assert contract.battery_min_soc <= settled.battery_soc <= contract.battery_max_soc
        assert settled.ev_soc * twin.nominal['ev_battery']['capacity'] >= minimum - 1e-5
        return dict(status='observed', probe_transitions=1, opening=asdict(opening), settled=asdict(settled),
                    action=asdict(action), prediction=asdict(predictions[int(degraded)]),
                    terminal_meter_source_step=settled.meter_source_step,
                    prediction_error_c=predictions[int(degraded)].temperature_c - settled.temperature_c,
                    contract_version=contract.version, contract_relaxed=False)
    finally:
        env.close()


def main():
    config = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    cases = []
    for start in config['physical_group_starts']['development']:
        for device in ('hvac', 'battery', 'ev'):
            runs = {f'{state}_{kind}': branch(start, device, active=kind == 'active', degraded=state == 'degraded')
                    for state in ('nominal', 'degraded') for kind in ('passive', 'active')}
            assert all(row['opening'] == runs['nominal_passive']['opening'] for row in runs.values())
            observed = all(row['status'] == 'observed' for row in runs.values())
            information = {'status': 'unassessable'}
            if observed:
                def response(row):
                    if device == 'battery':
                        return row['settled']['battery_soc']
                    channel = 'heating_kwh' if device == 'hvac' else 'ev_grid_kwh'
                    return dict(row['settled']['meters'])[channel]
                deltas = {state: response(runs[state + '_active']) - response(runs[state + '_passive'])
                          for state in ('nominal', 'degraded')}
                informative = abs(deltas['nominal'] - deltas['degraded']) > 1e-5
                information = dict(status='distinct_exact_meter_responses' if informative else 'uninformative',
                                   units='SOC fraction' if device == 'battery' else 'kWh', deltas=deltas,
                                   likelihood=((1., 0.), (0., 1.)) if informative else ((1.,), (1.,)),
                                   scope='matched deterministic witness; not a noisy-sensor likelihood fit')
            cases.append(dict(start=start, device=device,
                              tested_mechanism={'hvac': 'heating_capacity', 'battery': 'battery_efficiency', 'ev': 'ev_power'}[device],
                              branches=runs, information=information))
        print('PASS matched probe window', start, flush=True)
    denied = branch(4344, 'ev', active=True, authority=frozenset())
    exhausted = branch(4344, 'ev', active=True, used_probes=3)
    cancelled = branch(4344, 'ev', active=True, cancelled=True)
    assert denied['reason'] == 'authority_denied' and denied['probe_transitions'] == 0
    assert exhausted['reason'] == 'probe_budget_exhausted' and exhausted['probe_transitions'] == 0
    assert cancelled['reason'] == 'cancelled' and cancelled['probe_transitions'] == 0
    report = dict(status='PASS', scope='one-interval isolated probes with robust nominal/derated admission',
                  held_out_used=False, policy=POLICY, cases=cases, denied=denied, exhausted=exhausted, cancelled=cancelled,
                  limits=['Public exact-meter fixtures only', 'Denied probes are not counted as informative outcomes',
                          'Multi-step plans must revalidate at each observed cutoff',
                          'No claim of open-loop multi-step thermal coverage'])
    (ROOT / 'reports/setup/bounded_home_probe_validation.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print('PASS', len(cases), 'matched device/window cases and three zero-dispatch rejection cases')


if __name__ == '__main__':
    main()
