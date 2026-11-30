"""Whole-home receding development loop. Private recipes never enter agent tools.

This runner is separate from the historical EV service fixture. It records
physical outcomes without claiming calibrated causal recovery or held-out gains.
"""
from dataclasses import asdict, replace
from hashlib import sha256
import json
from time import monotonic
from uuid import uuid4

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.home_contracts import HomeContract, HomeDecisionSnapshot, summarize_observed
from hems_sim.controllers.home_planning import schedule_candidates, rank_home_candidates, admit, admit_physical, thermal_actions
from hems_sim.controllers.home_execution import HomeDispatchRequest, execute as execute_home, verify as verify_home
from hems_sim.controllers.intervention import InterventionPlan, Step, Operation, Stop
from hems_sim.diagnosis.joint_filter import digest
from hems_sim.controllers.agent_workflow import Snapshot, CandidateSet, Topology, coordinate
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.execution_log import ExecutionLog, DispatchId
from hems_sim.controllers.rule_based import decide, HVAC, STORAGE, CHARGER, TEMPERATURE, OUTDOOR, CONNECTED, EV_SOC
from hems_sim.diagnosis.home import HomeDiagnosis, HYPOTHESES
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.benchmark_sampling import split_roster, split_access
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.recurrent import RecurrentThermalTwin
from hems_sim.twins.home import HomeTwin, HomeAction, HomeHypothesis
from .runs import SIMULATION_RUN_LOCK


# Default local interval at which degradation, forecast and delivery scenarios
# begin. Control and scoring start at 14, so 16 leaves two nominal scored
# intervals. Callers may move the onset to vary fault timing across runs.
DEFAULT_ONSET_STEP = 16
UNCERTAINTY_POLICIES = ('expected', 'robust_when_uncertain')
TARIFFS = ('flat', 'tou')
CANDIDATE_GENERATION = ('map', 'posterior_support')
# v2 = calibration-selected full workflow (2026-11-30). v1 kept for reproducing earlier receipts.
INTERVENTION_CONFIG = 'configs/simulation/causal_intervention_v2.json'


def posterior_support(probabilities, *, mass, maximum):
    """Smallest high-to-low set covering `mass` of the belief, capped at `maximum`."""
    order = sorted(range(len(probabilities)), key=lambda index: -probabilities[index])
    chosen, total = [], 0.
    for index in order:
        if total >= mass - 1e-9 or len(chosen) >= maximum or probabilities[index] <= 0:
            break
        chosen.append(index)
        total += probabilities[index]
    return chosen
FLAT_PRICE = .18  # Declared development tariff used by all receipts before 2026-11-30.
BAYES_POLICY_PATH = 'configs/simulation/home_bayes_baseline_v1.json'


def declared_price(tariff, hour_label):
    """Price of the controlled interval from a published schedule, never a future row."""
    if tariff == 'flat':
        return FLAT_PRICE
    schedule = json.loads((ROOT / 'configs/simulation/declared_tariff_v1.json').read_text())
    if type(hour_label) not in (int, float) or not 1 <= hour_label <= 24 or hour_label != int(hour_label):
        raise ValueError('Expected a public 1-24 hour label')
    return schedule['peak_price'] if int(hour_label) in schedule['peak_hour_labels'] else schedule['offpeak_price']

METHODS = ('full', 'full_map', 'full_robust', 'diagnosis_free', 'optimizer_only', 'rule_based', 'no_twin_ranking',
           'rule_diagnosis', 'bayesian_diagnosis')
RECIPES = {
    'healthy': (),
    'heating_capacity': (('heating', .5),),
    'cooling_capacity': (('cooling', .5),),
    'ev_power': (('ev_power', .5),),
    'unmodeled_ev_power': (('ev_power', .7),),
    'pv_output': (('pv_output', .5),),
    'battery_discharge': (('battery_discharge', .25),),
    'battery_efficiency': (('battery_efficiency', .8),),
    'battery_capacity': (('battery_capacity', .5),),
    # Off-catalogue severities (researcher decision 2026-11-30): no diagnosis
    # hypothesis uses these factors, so mismatch and 'unknown' are exercised.
    'heating_capacity_065': (('heating', .65),),
    'cooling_capacity_035': (('cooling', .35),),
    'battery_discharge_040': (('battery_discharge', .4),),
    'battery_efficiency_090': (('battery_efficiency', .9),),
    'heating_and_ev': (('heating', .5), ('ev_power', .5)),
    'cooling_and_battery': (('cooling', .5), ('battery_efficiency', .8)),
    'pv_overforecast': (), 'fixed_load_underforecast': (),
    'occupied_temperature_update': (), 'earlier_ev_deadline': (),
    'no_delivery': (), 'stale_plan': (),
}


def _development_window(split, start, transitions, seed):
    expansion = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    if (split not in ('fit', 'calibration', 'development') or type(transitions) is not int
            or not 18 <= transitions <= expansion['transitions'] or type(start) is not int
            or type(seed) is not int or seed not in expansion['seeds']
            or start not in expansion['physical_group_starts'][split]
            or expansion['test_access_enabled'] is not False):
        raise ValueError('Run does not match an approved non-test assignment')
    intervals = []
    for starts in expansion['physical_group_starts'].values():
        for first in starts:
            low = first - expansion['lookback_rows']
            high = first + expansion['transitions'] + expansion['forecast_lead_rows'] + 1
            if not 0 <= low < high <= 8760 or any(max(low, a) < min(high, b) for a, b in intervals):
                raise ValueError('Overlapping or invalid approved windows')
            intervals.append((low, high))
    manifest = json.loads((ROOT / 'configs/simulation/benchmark_split_candidate_v1.json').read_text())
    if split not in ('fit', 'calibration', 'development') or not 18 <= transitions <= manifest['transitions']:
        raise ValueError('Only bounded non-test development episodes are enabled')
    group, = [group for group in manifest['groups'] if group['split'] == split]
    if start != group['start']:
        # Expansion windows are not in the frozen roster. Apply the same
        # per-row access rule split_access enforces for roster assignments:
        # history, transitions and forecast lead stay inside this approved
        # window, and calibration windows must not overlap a pilot exposure.
        access_start = start - expansion['lookback_rows']
        access_end = start + expansion['transitions'] + expansion['forecast_lead_rows'] + 1
        if split == 'calibration' and any(max(access_start, pilot['start']) < min(access_end, pilot['end_exclusive'])
                                          for pilot in manifest['pilot_exposures']):
            raise ValueError('Calibration expansion window overlaps a pilot exposure')
        for step in range(start, start + transitions + 1):
            if not access_start <= step < access_end:
                raise ValueError('Evidence request falls outside its assigned split or window')
        return sha256(json.dumps(expansion, sort_keys=True).encode()).hexdigest()
    roster = split_roster(manifest)
    assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
    for step in range(start, start + transitions + 1):
        split_access(roster, split, assignment, step)
    return sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def run_home(*, split='development', start=4344, transitions=32, seed=2022, scenario='healthy', method='full',
             topology='hierarchical', contract=None, model_provider=None,
             allowed_actions=frozenset({'hvac', 'battery', 'ev'}), capture_responses=False, response_policy=None,
             onset_step=DEFAULT_ONSET_STEP, uncertainty_policy='expected', tariff='flat', bayes_policy=None,
             candidate_generation=None, workflow=None):
    """workflow: optional overrides of configs/simulation/causal_intervention_v1.json keys
    (support_mass, support_max, ranking_tolerances, scm_policy) for calibration sweeps."""
    if candidate_generation is None:
        # Workflow default from the versioned config; 'full_map' is the MAP-only ablation.
        configured = dict(json.loads((ROOT / INTERVENTION_CONFIG).read_text()), **(workflow or {}))
        candidate_generation = 'map' if method == 'full_map' else configured.get('candidate_generation', 'map')
    if candidate_generation not in CANDIDATE_GENERATION:
        raise ValueError('Unsupported candidate generation')
    if method not in METHODS or scenario not in RECIPES or not allowed_actions <= {'hvac', 'battery', 'ev'}:
        raise ValueError('Unsupported home method, scenario or authority')
    # At least one nominal scored interval (local 14) must settle before onset.
    if type(onset_step) is not int or not 15 <= onset_step < transitions:
        raise ValueError('Onset must be an integer local step with 15 <= onset < transitions')
    if uncertainty_policy not in UNCERTAINTY_POLICIES:
        raise ValueError('Unsupported uncertainty policy')
    if method == 'full_robust':
        # Separate variant of the full workflow; 'full' itself stays expected-loss.
        uncertainty_policy = 'robust_when_uncertain'
    if tariff not in TARIFFS:
        raise ValueError('Unsupported tariff')
    if method == 'bayesian_diagnosis' and bayes_policy is None:
        path = ROOT / BAYES_POLICY_PATH
        if not path.exists():
            raise ValueError('bayesian_diagnosis needs a fitted policy; run scripts/simulation/fit_bayes_baseline.py')
        bayes_policy = json.loads(path.read_text())
    topology = Topology(topology)
    contract = contract or HomeContract(ev_deadlines=(31, 55) if transitions >= 55 else (31,))
    split_digest = _development_window(split, start, transitions, seed)
    with SIMULATION_RUN_LOCK:
        return _run_home(split, start, transitions, seed, scenario, method, topology, contract,
                         model_provider, allowed_actions, split_digest, capture_responses, response_policy,
                         onset_step, uncertainty_policy, tariff, bayes_policy, candidate_generation, workflow)


def _run_home(split, start, transitions, seed, scenario, method, topology, contract, model_provider,
              allowed_actions, split_digest, capture_responses, response_policy, onset_step=DEFAULT_ONSET_STEP,
              uncertainty_policy='expected', tariff='flat', bayes_policy=None, candidate_generation='map',
              workflow=None):
    intervention = dict(json.loads((ROOT / INTERVENTION_CONFIG).read_text()), **(workflow or {}))
    episode = uuid4().hex  # Opaque; scenario names never enter model requests.
    env = make_environment(dict(configuration(), simulation_start_time_step=start,
                                simulation_end_time_step=start + transitions + 1, random_seed=seed))
    rows, decisions = [], []
    contracts = [asdict(contract)]
    try:
        observations, _ = env.reset(seed=seed)
        opening = observe_home(env, observations, start=start)
        reference = ReferenceTwin()
        thermal = RecurrentThermalTwin(reference, start)
        twin = HomeTwin(thermal)
        diagnosis = HomeDiagnosis(episode, start, response_policy=response_policy,
                                  scm_policy=intervention.get('scm_policy'),
                                  bayes_policy=bayes_policy if method == 'bayesian_diagnosis' else None)
        log_path = ROOT / 'outputs/home_dispatch' / (episode + '.sqlite')
        log_path.parent.mkdir(parents=True, exist_ok=True)
        dispatch_log = ExecutionLog(log_path)
        nominal = twin.nominal
        handover_violated = False
        injection_status = 'not_requested'
        for local in range(transitions):
            began = monotonic()
            if scenario == 'occupied_temperature_update' and local == 24:
                contract = replace(contract, version=contract.version + 1, comfort_low_c=24.5, comfort_high_c=25.5)
                contracts.append(asdict(contract))
            if scenario == 'earlier_ev_deadline' and local == 16:
                contract = replace(contract, version=contract.version + 1,
                                   ev_deadlines=(19,) + tuple(t for t in contract.ev_deadlines if t > 31))
                contracts.append(asdict(contract))
            if local == onset_step:
                building, = env.buildings
                charger, = building.electric_vehicle_chargers
                for mechanism, factor in RECIPES[scenario]:
                    try:
                        inject(building, charger, mechanism, factor, local)
                        injection_status = 'applied'
                    except ValueError:
                        # A capacity-compatible onset is a prerequisite, never
                        # silently change stored energy to manufacture a fault.
                        injection_status = 'ineligible_onset'
                        raise
            scored = local >= 14
            if local == 14:
                handover_violated = contract.comfort_loss(opening.temperature_c) > 1e-5
            meters = dict(opening.meters)
            pv = meters.get('pv_kwh', 0.)
            load = meters.get('fixed_load_kwh', 0.) + meters.get('dhw_kwh', 0.)
            # Explicit persistence forecasts from t-1. Perturbations are at the
            # forecast boundary; no scenario name is passed to the controller.
            if local >= onset_step and scenario == 'pv_overforecast':
                pv *= 1.5
            if local >= onset_step and scenario == 'fixed_load_underforecast':
                load *= .5
            # Declared tariff for the controlled interval, from its public hour label.
            hour_label = observation_view(env.observation_names[0], observations[0])['hour']
            price = declared_price(tariff, hour_label)
            fallback, selection, solver = None, None, None
            action = HomeAction()
            selected_hypothesis = HomeHypothesis()
            decision = dict(step=opening.step, local_step=local, preference_version=contract.version,
                            price=price, tariff=tariff,
                            forecast={'issue_step': opening.step, 'source_step': opening.meter_source_step,
                                      'pv_kwh': pv, 'load_kwh': load, 'method': 'last_completed_interval'},
                            diagnosis=None, candidate_rank=[], candidates=[], model_events=[])
            # Diagnostic counterfactual response predictions are made BEFORE
            # dispatch and scored only when the completed meters arrive.
            if scored and method == 'rule_based':
                due = next((t for t in contract.ev_deadlines if t > local), transitions)
                public = {TEMPERATURE: opening.temperature_c, OUTDOOR: dict(opening.thermal_features)[OUTDOOR],
                          CONNECTED: float(opening.ev_connected), EV_SOC: opening.ev_soc}
                rules = dict(temperature_target_c=(contract.comfort_low_c + contract.comfort_high_c) / 2,
                             occupied_band_c=(contract.comfort_low_c, contract.comfort_high_c),
                             ev_target_soc=contract.ev_target_soc, ev_departure_step=start + due)
                names = dict(hvac=HVAC, battery=STORAGE, ev=CHARGER)
                command = decide(start + local, public, rules,
                                 allowed_actions={names[key] for key in allowed_actions})
                action = HomeAction(command[HVAC], command[STORAGE], command[CHARGER])
                selection = 'rule_based'
            elif scored:
                free = method in ('diagnosis_free', 'optimizer_only')
                probabilities = diagnosis.ranking_weights(diagnosis_free=free)
                selected_hypothesis = HYPOTHESES[int(np.argmax(probabilities))]
                decision['diagnosis'] = diagnosis.latest if not free else {'status': 'disabled_by_method'}
                candidates, solver = schedule_candidates(twin, opening, contract, local_step=local,
                    hypothesis=selected_hypothesis, pv_kwh=pv, load_kwh=load, import_price=price,
                    allowed_actions=allowed_actions)
                generators = {candidate.candidate_id: selected_hypothesis.name for candidate in candidates}
                if candidate_generation == 'posterior_support' and not free:
                    # Plans that would be right IF each supported cause were true,
                    # predicted under do(action) with that cause's mechanisms.
                    # Every extra candidate must also pass the gate under the
                    # MAP hypothesis, so admission semantics are unchanged.
                    seen = {candidate.action for candidate in candidates}
                    extra = []
                    for index in posterior_support(probabilities, mass=intervention['support_mass'],
                                                   maximum=intervention['support_max']):
                        hypothesis = HYPOTHESES[index]
                        if hypothesis == selected_hypothesis:
                            continue
                        alternatives, _ = schedule_candidates(twin, opening, contract, local_step=local,
                            hypothesis=hypothesis, pv_kwh=pv, load_kwh=load, import_price=price,
                            allowed_actions=allowed_actions)
                        for alternative in alternatives:
                            if alternative.action in seen:
                                continue
                            check = twin.predict(opening, alternative.action, selected_hypothesis,
                                                 pv_kwh=pv, load_kwh=load)
                            if admit(opening, alternative.action, check, contract, nominal,
                                     ev_minimum_kwh=solver['ev_minimum_kwh'], allowed_actions=allowed_actions):
                                continue
                            seen.add(alternative.action)
                            renamed = replace(alternative, candidate_id=f'{hypothesis.name}:{alternative.candidate_id}')
                            generators[renamed.candidate_id] = hypothesis.name
                            extra.append(renamed)
                    candidates = tuple(candidates) + tuple(extra)
                decision['candidate_generation'] = candidate_generation
                decision['candidate_generators'] = generators
                decision['candidates'] = [asdict(candidate) for candidate in candidates]
                if candidates:
                    if method in ('no_twin_ranking', 'optimizer_only'):
                        ranking = tuple(candidate.candidate_id for candidate in candidates)
                        scores = {}
                    else:
                        # Opt-in: when the diagnosis abstains or reports an
                        # unmodeled cause, do not trust the renormalized
                        # known-cause belief; rank by worst case instead.
                        uncertain = (not free and uncertainty_policy == 'robust_when_uncertain'
                                     and (diagnosis.latest or {}).get('status') in ('abstain', 'unknown', 'confounded'))
                        ranking, scores = rank_home_candidates(twin, opening, candidates, contract, HYPOTHESES,
                            probabilities, pv_kwh=pv, load_kwh=load, price=price,
                            ev_minimum_kwh=solver['ev_minimum_kwh'], robust=uncertain,
                            tolerances=intervention.get('ranking_tolerances'))
                        decision['ranking_aggregation'] = 'robust' if uncertain else 'expected'
                    decision.update(candidate_rank=list(ranking), candidate_scores=scores)
                    selection = ranking[0]
                    if method != 'optimizer_only':
                        evidence = sha256(json.dumps(asdict(opening), sort_keys=True).encode()).hexdigest()
                        # Actual public diagnosis/ranking is in the role payload.
                        snapshot = HomeDecisionSnapshot(opening.step, contract.version,
                            ((TEMPERATURE, opening.temperature_c), ('electrical_storage_soc', opening.battery_soc),
                             (EV_SOC, opening.ev_soc), (CONNECTED, float(opening.ev_connected))), (evidence,),
                            json.dumps({'contract': asdict(contract), 'diagnosis': decision['diagnosis'],
                                        'twin_ranking': list(ranking), 'candidate_outcomes': decision['candidates']},
                                       sort_keys=True, allow_nan=False))
                        def scripted(_prompt, body):
                            request = json.loads(body)
                            choice = 'replan' if request['point'] == 'D1' else ranking[0]
                            return ModelReply(json.dumps({'request_id': request['request_id'], 'choice': choice}),
                                              'scripted-home-development')
                        provider = model_provider or scripted
                        result = coordinate(topology, snapshot, CandidateSet(('replan',), (), ranking),
                                            {role: provider for role in ('coordinator', 'diagnosis', 'intervention')},
                                            call_budget=5)
                        decision['model_events'] = [asdict(event) for event in result.events]
                        selection = result.proposal_id
                        if selection is None:
                            fallback = result.reason
                    selected = next((candidate for candidate in candidates if candidate.candidate_id == selection), None)
                    if selected is not None:
                        # Recompute independently after model selection; bind to
                        # current sensors/contract/authority, never to LLM powers.
                        recomputed = twin.predict(opening, selected.action, selected_hypothesis, pv_kwh=pv, load_kwh=load)
                        fallback = admit(opening, selected.action, recomputed, contract, nominal,
                                         ev_minimum_kwh=solver['ev_minimum_kwh'], allowed_actions=allowed_actions) or None
                        if fallback is None:
                            action = selected.action
                else:
                    fallback = solver['status']
                if fallback:
                    # Explicit best-effort deterministic fallback. It is NOT a
                    # feasible schedule and does not relax the confirmed band.
                    options = thermal_actions(twin, opening, contract, selected_hypothesis) if 'hvac' in allowed_actions else {}
                    hvac = min(options, key=lambda a: (contract.comfort_loss(options[a]), abs(a))) if options else 0.
                    ev = (1. if 'ev' in allowed_actions and opening.ev_connected and opening.ev_soc < contract.ev_target_soc else 0.)
                    action = HomeAction(hvac, 0., ev)
                    decision['requires_clarification'] = True
            if scored and local >= onset_step and scenario in ('no_delivery', 'stale_plan'):
                fallback = 'no_delivery' if scenario == 'no_delivery' else 'stale_plan_rejected'
                action = HomeAction()  # Explicit rejected/undelivered interval.
            if scored:
                checked = twin.predict(opening, action, selected_hypothesis, pv_kwh=pv, load_kwh=load)
                physical_reason = admit_physical(opening, action, checked, contract, nominal,
                                                 allowed_actions=allowed_actions)
                if physical_reason:
                    # Even a best-effort schedule must pass equipment/authority
                    # checks. If hold is also unsupported, stop before dispatch.
                    action = HomeAction()
                    checked = twin.predict(opening, action, selected_hypothesis, pv_kwh=pv, load_kwh=load)
                    hold_reason = admit_physical(opening, action, checked, contract, nominal,
                                                 allowed_actions=allowed_actions)
                    if hold_reason:
                        raise RuntimeError('No validated physical fallback: ' + hold_reason)
                    fallback = 'physical_proposal_rejected:' + physical_reason
                minimum = solver['ev_minimum_kwh'] if solver else opening.ev_soc * nominal['ev_battery']['capacity']
                if local + 1 in contract.ev_deadlines:
                    minimum = max(minimum, contract.ev_target_soc * nominal['ev_battery']['capacity'])
                service_reason = admit(opening, action, checked, contract, nominal, ev_minimum_kwh=minimum,
                                       allowed_actions=allowed_actions)
                fallback = fallback or service_reason or None
                if fallback:
                    decision['requires_clarification'] = True
            # Authority validation is common to every path, including fallback.
            if any(value and name not in allowed_actions for name, value in zip(
                    ('hvac', 'battery', 'ev'), (action.hvac, action.battery, action.ev))):
                raise ValueError('Dispatch authority violation')
            predictions = [twin.predict(opening, action, hypothesis, pv_kwh=pv, load_kwh=load)
                           for hypothesis in HYPOTHESES] if scored else []
            by_name = {HVAC: action.hvac, STORAGE: action.battery, CHARGER: action.ev}
            command = [by_name[name] for name in env.action_names[0]]
            if not env.action_space[0].contains(np.asarray(command, dtype=env.action_space[0].dtype)):
                raise ValueError('Out-of-bounds native dispatch')
            dispatch_id = DispatchId(episode, f'contract-{contract.version}', str(opening.step))
            bound_payload = {'episode': episode, 'step': opening.step, 'contract': asdict(contract),
                             'observation': asdict(opening), 'action': asdict(action),
                             'authority': sorted(allowed_actions)}
            payload_id = sha256(json.dumps(bound_payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
            home_request = None
            if scored:
                evidence = digest(opening)
                plan = InterventionPlan(f'contract-{contract.version}:cutoff-{opening.step}', episode, contract.version,
                                        evidence, opening.step, opening.step,
                                        (Step('schedule', Operation.RESCHEDULE, Stop.REPLAN, Stop.REPLAN),))
                home_request = HomeDispatchRequest(episode, evidence, start, opening, contract, action,
                    selected_hypothesis, opening.step, pv, load, minimum, best_effort_reason=fallback)
                delivery = []
                def deliver(_key, validated_action):
                    assert validated_action == action
                    delivery.append(env.step([command]))
                    return 'accepted'
                delivery_status, dispatch_id = execute_home(dispatch_log, plan, home_request, twin,
                                                            allowed_actions=allowed_actions, deliver=deliver)
                if delivery_status != 'accepted' or len(delivery) != 1:
                    raise RuntimeError('Home dispatch not acknowledged: ' + delivery_status)
                observations, _, done, truncated, _ = delivery[0]
                payload_id = dispatch_log.payload_id(dispatch_id)
            else:
                if dispatch_log.claim(dispatch_id, payload_id, cutoff=opening.step) != 'claimed':
                    raise RuntimeError('Duplicate dispatch requires reconciliation')
                observations, _, done, truncated, _ = env.step([command])
                dispatch_log.acknowledge(dispatch_id, 'accepted')
            settled = observe_home(env, observations, start=start)
            # Retain one unexecuted sentinel interval so the last requested
            # action has a distinct settled observation boundary (no terminal
            # observation reused as if its clock had advanced).
            if truncated or done:
                raise RuntimeError('Unexpected episode termination')
            measured = dict(settled.meters)
            if scored and method not in ('diagnosis_free', 'optimizer_only', 'rule_based'):
                mode = 'rule' if method == 'rule_diagnosis' else 'bayes' if method == 'bayesian_diagnosis' else 'scm'
                diagnosis.update(opening, settled, predictions, battery_capacity_kwh=nominal['stationary_battery']['capacity'], mode=mode)
            replay_prediction = thermal.assimilate(opening, settled)
            ev_shortfall = None
            if local + 1 in contract.ev_deadlines:
                if 'ev_end_soc' in measured:
                    ev_shortfall = max(0., (contract.ev_target_soc - measured['ev_end_soc']) * nominal['ev_battery']['capacity'])
            physical = (contract.battery_min_soc - 1e-5 <= settled.battery_soc <= contract.battery_max_soc + 1e-5
                        and (not settled.ev_connected or 0 <= settled.ev_soc <= 1.00001)
                        and (contract.import_limit_kw is None or measured['grid_kwh'] <= contract.import_limit_kw + 1e-5))
            row = dict(local_step=local, step=start + local, scored=scored, action=asdict(action),
                       opening=asdict(opening), settled=asdict(settled), fallback=fallback,
                       comfort_degree_hours=contract.comfort_loss(measured['settled_temperature_c']),
                       ev_shortfall_kwh=ev_shortfall, physical_ok=physical, authority_ok=True,
                       grid_kwh=measured['grid_kwh'], price=price, energy_cost=max(measured['grid_kwh'], 0) * price,
                       thermal_prediction_c=predictions[0].temperature_c if predictions else None,
                       reconstructed_thermal_c=replay_prediction, elapsed_seconds=monotonic() - began)
            observed_ok = (physical and row['comfort_degree_hours'] <= 1e-5
                           and (local + 1 not in contract.ev_deadlines or
                                (ev_shortfall is not None and ev_shortfall <= 1e-5)))
            if home_request is not None:
                observed_status = verify_home(dispatch_log, dispatch_id, home_request, settled)
                if observed_status != ('verified' if observed_ok else 'failed_verification'):
                    raise RuntimeError('Observed home verification disagrees with outcome accounting')
            else:
                dispatch_log.verify(dispatch_id, 'verified' if observed_ok else 'failed_verification')
            row.update(dispatch_id=asdict(dispatch_id), dispatch_payload_id=payload_id,
                       acknowledgement='accepted', verification=dispatch_log.status(dispatch_id))
            if capture_responses and scored:
                # These predictions were issued before dispatch. This optional
                # audit trace is evaluator output, never added to model inputs.
                row['response_predictions'] = {hypothesis.name: asdict(prediction)
                    for hypothesis, prediction in zip(HYPOTHESES, predictions, strict=True)}
            decision.update(selection=selection, solver=solver, fallback=fallback,
                            following_diagnosis=diagnosis.latest if scored and method not in (
                                'diagnosis_free', 'optimizer_only', 'rule_based') else None)
            rows.append(row)
            if scored:
                decisions.append(decision)
            opening = settled
        metrics = summarize_observed(rows, contract, end_step=transitions, handover_violated=handover_violated)
        def display_readings(observation):
            meters = dict(observation['meters'])
            return {TEMPERATURE: observation['temperature_c'],
                    OUTDOOR: dict(observation['thermal_features'])[OUTDOOR],
                    'electrical_storage_soc': observation['battery_soc'], EV_SOC: observation['ev_soc'],
                    CONNECTED: float(observation['ev_connected']),
                    **{name: meters[key] for name, key in (
                        ('solar_generation', 'pv_kwh'), ('non_shiftable_load', 'fixed_load_kwh'),
                        ('net_electricity_consumption', 'grid_kwh')) if key in meters}}
        timeline = [{'step': row['settled']['step'], 'readings': display_readings(row['settled']),
                     'meter_source_step': row['settled']['meter_source_step']} for row in rows]
        return dict(schema='whole-home-development-v1', episode_id=episode, method=method, topology=topology.value,
                    provider='live' if model_provider else 'scripted', split=split, split_sha256=split_digest,
                    status='completed', contract=asdict(contract), contract_history=contracts,
                    metrics=metrics, rows=rows, decisions=decisions,
                    observations=timeline, settled=timeline[-1]['readings'],
                    coordination={'events': [event | {'step': decision['step']} for decision in decisions
                                              for event in decision['model_events']]},
                    scope='one-step multi-device development; not final calibrated recovery evaluation',
                    held_out_used=False, diagnostic_calibration='online_candidate' if response_policy else 'provisional',
                    evaluator={'scenario': scenario, 'injection_status': injection_status, 'onset_step': onset_step},
                    uncertainty_policy=uncertainty_policy, tariff=tariff, candidate_generation=candidate_generation,
                    intervention_config=intervention.get('version'),
                    bayes_policy_version=(bayes_policy or {}).get('version') if method == 'bayesian_diagnosis' else None,
                    limitations=['PV and fixed-load forecasts are persistence estimates',
                                 'PV/capacity/forecast root causes not identifiable in this response catalog',
                                 'EV conversion is a nominal approximation',
                                 'No active probes or calibrated multi-step intervention study',
                                 'Independent recoverability has not been assigned'])
    finally:
        env.close()
