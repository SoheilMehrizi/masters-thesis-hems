"""Whole-home receding development loop. Private recipes never enter agent tools.

This runner is separate from the historical EV service fixture. It records
physical outcomes without claiming calibrated causal recovery or held-out gains.
"""
from copy import deepcopy
from dataclasses import asdict, replace
from math import isfinite
from hashlib import sha256
import json
from collections import Counter, deque
from time import monotonic
from uuid import uuid4

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.home_contracts import (HomeContract, HomeDecisionSnapshot, summarize_observed,
                                                 EV_TOLERANCE_KWH)
from hems_sim.controllers.home_planning import schedule_candidates, rank_home_candidates, admit, admit_physical, thermal_actions
from hems_sim.simulation.buildings import building_context, REFERENCE_BUILDING
from hems_sim.diagnosis.adaptive import AdaptiveModel
from hems_sim.controllers.home_horizon import rank_sequences, preconditions_hold, HorizonState, ASSUMPTIONS as HORIZON_ASSUMPTIONS
from hems_sim.controllers.home_execution import HomeDispatchRequest, execute as execute_home, verify as verify_home
from hems_sim.controllers.intervention import InterventionPlan, Step, Operation, Stop
from hems_sim.diagnosis.joint_filter import digest
from hems_sim.controllers.agent_workflow import KEEP_SCHEDULE, Snapshot, CandidateSet, Topology, coordinate
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.diagnosis.disposition import Diagnosis
from hems_sim.controllers.execution_log import ExecutionLog, DispatchId
from hems_sim.controllers.rule_based import decide, HVAC, STORAGE, CHARGER, TEMPERATURE, OUTDOOR, CONNECTED, EV_SOC
from hems_sim.diagnosis.home import HomeDiagnosis, HYPOTHESES, SCALES as PROBE_SCALES
from hems_sim.diagnosis.bounded_home_probe import select_probe
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home, corrupt, validate_noise, without_response_meters
from hems_sim.simulation.degradation import inject, install_thermal_mismatch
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
# One EV deadline tolerance everywhere (fix 2026-12-04): METRICS_PROTOCOL epsilon_E.
# Approved 2026-11-30 (season-stratified). v1 windows remain a subset of it.
SPLIT_CONFIG = 'configs/simulation/stratified_split_v2.json'
TWIN_MISMATCH_KEYS = ('hvac_power', 'ev_conversion', 'battery_efficiency')
CANDIDATE_GENERATION = ('map', 'posterior_support')
# v2 = calibration-selected full workflow (2026-11-30). v1 kept for reproducing earlier receipts.
INTERVENTION_CONFIG = 'configs/simulation/causal_intervention_v3.json'


NOISE_SENSOR, NOISE_MISSING = 0, 1


def noise_stream(seed, start, boundary, channel):
    """Independent generator per (seed, window start, observation boundary, channel).

    boundary 0 is the opening observation, k the observation settled after local step k-1.
    """
    return np.random.default_rng([seed, start, 7, boundary, channel])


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

RULE_TUNED_CONFIG = 'configs/simulation/rule_baseline_v2.json'
# 'oracle_witness' is an EVALUATOR-ONLY recoverability witness: it is given the
# true injected mechanism and severity. It is never a compared method.
ORACLE_FIELDS = {'heating': 'heating_scale', 'cooling': 'cooling_scale', 'ev_power': 'ev_power_scale',
                 'battery_discharge': 'battery_discharge_scale', 'battery_efficiency': 'battery_efficiency_scale'}


def reference_engine(method, policy, agent=None):
    if method not in REFERENCE_DIAGNOSERS:
        return None
    from hems_sim.diagnosis.reference_baselines import AgenticFDD, DiagnosticBN, EECL
    kind = REFERENCE_DIAGNOSERS[method]
    if kind == 'afdd':
        return AgenticFDD(policy, HYPOTHESES, agent=agent)
    return (DiagnosticBN if kind == 'dbn' else EECL)(policy, HYPOTHESES)


def oracle_hypothesis(scenario, local, onset_step):
    """True mechanism and severity in force during local hour `local` (evaluator only)."""
    fields = {}
    if local >= onset_step:
        fields.update({ORACLE_FIELDS[m]: f for m, f in RECIPES[scenario] if m in ORACLE_FIELDS})
        for offset, mechanism, factor in LATE_RECIPES.get(scenario, ()):
            if local >= onset_step + offset and mechanism in ORACLE_FIELDS:
                fields[ORACLE_FIELDS[mechanism]] = factor
        if scenario in INTERMITTENT and intermittent_active(scenario, local, onset_step):
            mechanism, factor = INTERMITTENT[scenario]
            fields[ORACLE_FIELDS[mechanism]] = factor
    return HomeHypothesis('oracle-truth', tuple(sorted(fields)), **fields)


PROBE_POLICY_CONFIG = 'configs/simulation/notebook_study_candidate_v1.json'  # approved 2026-11-27
# H-S1 conditional multi-step plans: development candidate, pending approval.
PLAN_CONFIG = 'configs/simulation/conditional_plan_candidate_v1.json'
METHODS = ('oracle_witness', 'full', 'full_active', 'full_map', 'full_robust', 'rule_based_tuned', 'diagnosis_free', 'optimizer_only', 'rule_based', 'no_twin_ranking',
           'rule_diagnosis', 'bayesian_diagnosis', 'full_lookahead', 'full_conditional', 'adaptive_model',
           'shared_fallback', 'dbn_diagnosis', 'eecl_diagnosis', 'agentic_fdd_diagnosis', 'el_makroum', 'la_upahem',
           'direct_llm')
# Supplementary reference controllers, whole-home adapters (approved 2026-12-04):
# controllers.whole_home_baselines. Not diagnosis methods.
PAPER_CONTROLLERS = ('el_makroum', 'la_upahem')
UPAHEM_ACTORS_PATH = 'configs/simulation/la_upahem_actors_v1.json'
# Reference-paper diagnosers substituted for the SCM (approved 2026-12-04); fitted per house
# by scripts/simulation/fit_reference_diagnosers.py on fit (and calibration) windows.
REFERENCE_DIAGNOSERS = {'dbn_diagnosis': 'dbn', 'eecl_diagnosis': 'eecl', 'agentic_fdd_diagnosis': 'afdd'}
REFERENCE_POLICY_PATH = 'configs/simulation/reference_diagnosers_v1.json'
REFERENCE_POLICY_TEST_PATH = 'configs/simulation/reference_diagnosers_v1_test.json'
# 'shared_fallback' is an EVALUATOR-ONLY neutral prefix controller for the fixed-time
# handover cohort (decision 2026-12-04): the deterministic best-effort fallback that every
# method shares (comfort-first HVAC under the nominal model, EV charged while below
# target, battery idle). It is never a compared method.
NO_DIAGNOSIS = ('diagnosis_free', 'optimizer_only', 'rule_based', 'rule_based_tuned', 'oracle_witness',
                'adaptive_model', 'shared_fallback', 'el_makroum', 'la_upahem')
HORIZON_METHODS = ('full_lookahead', 'full_conditional')
# D5 payload contract v2 (researcher approval 2026-12-01, after the live pilot):
# state the objective the Twin ranking optimizes, give each offered candidate its
# scored components with floating-point noise removed, and merge candidates whose
# commands are identical so names alone cannot drive the choice.
D5_OBJECTIVE = ('Candidates are scored by the Digital Twin under the current diagnosis belief, lexicographically: '
                '(1) unsupported_outcome (0 = within model support), (2) ev_shortfall_kwh against the progress needed '
                'for the next deadline, (3) comfort_violation_degree_hours outside the confirmed comfort band (any '
                'temperature inside the band scores 0; the band centre is not preferred), (4) energy_cost under the '
                'declared tariff, net of stored-battery value. A lower value is better; a difference only matters if '
                'all earlier components are equal. twin_ranking lists the offered candidates in this order. Values '
                'below 1e-9 are reported as 0.')
SCORE_FIELDS = ('unsupported_outcome', 'ev_shortfall_kwh', 'comfort_violation_degree_hours', 'energy_cost')


def state_digest(observation):
    """Digest of the true plant state used to certify a common handover."""
    record = dict(temperature=round(observation.temperature_c, 9), battery=round(observation.battery_soc, 9),
                  ev=round(observation.ev_soc, 9), connected=observation.ev_connected, step=observation.step)
    return sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def public_value(value):
    """Remove floating-point noise before a value is shown to a language model."""
    if isinstance(value, float):
        return 0. if abs(value) < 1e-9 else round(value, 4)
    if isinstance(value, dict):
        return {k: public_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [public_value(v) for v in value]
    return value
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
    # Scenarios approved 2026-12-04 (Part 1); their mechanisms are applied below.
    'temperature_sensor_bias': (),
    'intermittent_ev_power': (),
    'sequential_heating_then_ev': (('heating', .5),),
}
# Second fault of a sequential (cascading) scenario: (hours after onset, mechanism, factor).
LATE_RECIPES = {'sequential_heating_then_ev': ((4, 'ev_power', .5),)}
# Intermittent fault: the mechanism is derated in alternate hours from onset (on, off, on, ...).
INTERMITTENT = {'intermittent_ev_power': ('ev_power', .5)}
# Controller-side sensor fault: indoor temperature reads this much high from onset.
# Not a catalogue cause (truth is outside every diagnoser's catalogue; abstention is correct).
SENSOR_BIAS_C = {'temperature_sensor_bias': .7}


def intermittent_active(scenario, local, onset_step):
    return scenario in INTERMITTENT and local >= onset_step and (local - onset_step) % 2 == 0


def biased(observation, delta_c):
    """The controller's view of an observation from a biased indoor temperature sensor."""
    meters = tuple((k, v + delta_c if k == 'settled_temperature_c' else v) for k, v in observation.meters)
    return replace(observation, temperature_c=observation.temperature_c + delta_c, meters=meters)


def _held_out_window(start, transitions, seed, expansion):
    """Test-split access, allowed only under a valid protocol freeze (P8.1)."""
    from hems_sim.experiments import protocol_freeze
    freeze = protocol_freeze.load_freeze()
    seeds = list(expansion['seeds'])
    if type(seed) is int and seed not in seeds:  # fresh Kalman-filter test seeds, only under a valid filter freeze
        from hems_sim.experiments.filter_freeze import filter_test_seeds
        seeds += filter_test_seeds()
    if type(seed) is int and seed not in seeds:  # fresh Jev test seeds (P7.9/H5), only under a valid Jev freeze
        from hems_sim.experiments.jev_freeze import jev_test_seeds
        seeds += jev_test_seeds()
    if (freeze is None or type(transitions) is not int or not 18 <= transitions <= expansion['transitions']
            or type(start) is not int or type(seed) is not int or seed not in seeds
            or start not in expansion['physical_group_starts']['test']):
        raise ValueError('Run does not match an approved non-test assignment')
    access_start = start - expansion['lookback_rows']
    access_end = start + expansion['transitions'] + expansion['forecast_lead_rows'] + 1
    for step in range(start, start + transitions + 1):
        if not access_start <= step < access_end:
            raise ValueError('Evidence request falls outside its assigned split or window')
    return sha256(json.dumps(dict(split=expansion, freeze=freeze['freeze_id']), sort_keys=True).encode()).hexdigest()


COMFORT_HANDLER_KEYS = ('k', 'window', 'min_samples', 'margin_cap_c', 'bias', 'bias_cap_c')


def validate_comfort_handler(handler):
    """Noise-aware comfort handler (researcher approval 2026-12-06), opt-in.

    The planner otherwise picks the least HVAC effort whose PREDICTED temperature just
    reaches the comfort band edge, so any sensor noise or model bias tips the plant out.
    The handler plans against a band that is shifted by the mean one-step prediction
    error (bias) and shrunk by k times its spread (margin), both estimated online from the
    controller's own measured-minus-predicted temperatures. Evaluation and the safety gate
    keep the confirmed contract band.
    """
    defaults = dict(k=1., window=6, min_samples=3, margin_cap_c=.3, bias=True, bias_cap_c=.3)
    if not isinstance(handler, dict) or set(handler) - set(COMFORT_HANDLER_KEYS):
        raise ValueError('Invalid comfort handler')
    handler = dict(defaults, **handler)
    if (type(handler['k']) not in (int, float) or not 0 <= handler['k'] <= 5
            or type(handler['window']) is not int or not 2 <= handler['window'] <= 48
            or type(handler['min_samples']) is not int or not 1 <= handler['min_samples'] <= handler['window']
            or type(handler['margin_cap_c']) not in (int, float) or not 0 <= handler['margin_cap_c'] <= .4
            or type(handler['bias']) is not bool
            or type(handler['bias_cap_c']) not in (int, float) or not 0 <= handler['bias_cap_c'] <= .5):
        raise ValueError('Invalid comfort handler')
    return handler


def planning_contract(contract, residuals, handler):
    """Band the planner aims at; returns (contract, record). Identity without a handler."""
    if handler is None:
        return contract, None
    values = list(residuals)
    record = dict(samples=len(values), bias_c=0., margin_c=0.)
    if len(values) < handler['min_samples']:
        return contract, record
    mean = float(np.mean(values))
    spread = float(np.std(values))
    bias = float(np.clip(mean, -handler['bias_cap_c'], handler['bias_cap_c'])) if handler['bias'] else 0.
    margin = min(handler['k'] * spread, handler['margin_cap_c'])
    low, high = contract.comfort_low_c - bias + margin, contract.comfort_high_c - bias - margin
    if high - low < .1:  # keep a usable band; centre it on the shifted band
        centre = (contract.comfort_low_c + contract.comfort_high_c) / 2 - bias
        low, high = centre - .05, centre + .05
    record.update(bias_c=bias, margin_c=margin, low_c=low, high_c=high)
    return replace(contract, comfort_low_c=low, comfort_high_c=high), record


def _development_window(split, start, transitions, seed):
    expansion = json.loads((ROOT / SPLIT_CONFIG).read_text())
    if split == 'test' and expansion['test_access_enabled'] is False:
        # The approved split file stays immutable (test_access_enabled False); held-out
        # access is granted only by the separate, hash-checked protocol freeze.
        return _held_out_window(start, transitions, seed, expansion)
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
             candidate_generation=None, workflow=None, observation_noise=None, twin_mismatch=None,
             ev_profile='fixed', probe_magnitudes=None, handover=None, building=None,
             allow_uncalibrated=False, plant_thermal_bias=None, decision_points=('D1', 'D5'),
             diagnosis_ablations=(), twin_sync=True, payload_ablation=None, gate_mode='flag', afdd_agent=None,
             comfort_handler=None, d2_abstention=None, observation_filter=None):
    """workflow: optional overrides of configs/simulation/causal_intervention_v1.json keys
    (support_mass, support_max, ranking_tolerances, scm_policy) for calibration sweeps.
    plant_thermal_bias: plant-Twin structural mismatch (decision 2026-12-04). A constant
    added to the PLANT's normalized LSTM temperature output for the whole episode; the
    Twin keeps the unbiased model. None = the Twin and plant share the same model."""
    # Ablation switches (approved 2026-12-04): diagnosis_ablations -> HomeDiagnosis;
    # twin_sync=False lets the thermal Twin run open-loop on its own predictions in scored
    # hours; payload_ablation='no_diagnosis' withholds the diagnosis from the model payload;
    # gate_mode='block' replaces an action predicted to miss comfort/EV with the fallback.
    if type(twin_sync) is not bool or payload_ablation not in (None, 'no_diagnosis') \
            or gate_mode not in ('flag', 'block'):
        raise ValueError('Invalid ablation switch')
    ablation = dict(diagnosis_ablations=tuple(diagnosis_ablations), twin_sync=twin_sync,
                    payload_ablation=payload_ablation, gate_mode=gate_mode)
    if comfort_handler is not None:
        ablation['comfort_handler'] = validate_comfort_handler(comfort_handler)
    if observation_filter is not None:  # opt-in Kalman temperature estimate for planning (2026-12-07)
        from hems_sim.simulation.observation_filter import validate_filter
        ablation['observation_filter'] = validate_filter(observation_filter)
    if d2_abstention is not None:  # opt-in D2 policy (fix 2026-12-06; agent_workflow.D2_ABSTENTION_POLICIES)
        from hems_sim.controllers.agent_workflow import D2_ABSTENTION_POLICIES
        if d2_abstention not in D2_ABSTENTION_POLICIES:
            raise ValueError('Invalid D2 abstention policy')
        ablation['d2_abstention'] = d2_abstention
    decision_points = tuple(decision_points)
    if decision_points not in (('D1', 'D5'), ('D1', 'D2', 'D5')):
        raise ValueError('decision_points must be (D1, D5) or (D1, D2, D5)')
    if plant_thermal_bias is not None and (type(plant_thermal_bias) not in (int, float)
                                           or not isfinite(plant_thermal_bias) or abs(plant_thermal_bias) > .2):
        raise ValueError('Invalid plant thermal bias')
    observation_noise = validate_noise(observation_noise)
    if twin_mismatch is not None and (set(twin_mismatch) - set(TWIN_MISMATCH_KEYS) or not all(
            type(v) in (int, float) and isfinite(v) and v > 0 for v in twin_mismatch.values())):
        raise ValueError('Invalid Twin mismatch condition')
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
    house = building_context(building)
    calibration = house['calibration']
    if house['building'] != REFERENCE_BUILDING:
        # Per-house re-fitted parameters (researcher decision 2026-12-02).
        if calibration is None and method != 'oracle_witness' and not allow_uncalibrated:
            raise ValueError('House is not calibrated yet; run scripts/simulation/calibrate_house.py')
        if calibration is not None:
            workflow = dict(workflow or {})
            workflow.setdefault('scm_policy', calibration['scm_policy'])
            workflow.setdefault('rule_gains', calibration['rule_gains'])
            if method == 'bayesian_diagnosis' and bayes_policy is None:
                bayes_policy = calibration['bayes_policy']
    if method == 'bayesian_diagnosis' and bayes_policy is None:
        path = ROOT / BAYES_POLICY_PATH
        if not path.exists():
            raise ValueError('bayesian_diagnosis needs a fitted policy; run scripts/simulation/fit_bayes_baseline.py')
        bayes_policy = json.loads(path.read_text())
    reference_policy = None
    if method in REFERENCE_DIAGNOSERS:
        path = ROOT / REFERENCE_POLICY_PATH
        if not path.exists():
            raise ValueError(method + ' needs fitted policies; run scripts/simulation/fit_reference_diagnosers.py')
        policies = json.loads(path.read_text())['houses']
        # Held-out test houses (fitted after the protocol freeze by the same rules on their own
        # fit/calibration windows) live in a supplement so the frozen file stays unchanged.
        supplement = ROOT / REFERENCE_POLICY_TEST_PATH
        if house['building'] not in policies and house['role'] == 'test' and supplement.exists():
            policies = json.loads(supplement.read_text())['houses']
        if house['building'] not in policies:
            raise ValueError(method + ' has no fitted policy for ' + house['building'])
        reference_policy = policies[house['building']][REFERENCE_DIAGNOSERS[method]]
    ablation['reference_policy'] = reference_policy
    ablation['afdd_agent'] = afdd_agent
    topology = Topology(topology)
    if ev_profile not in ('fixed', 'varied'):
        raise ValueError('Unsupported EV profile')
    if contract is None and ev_profile == 'varied':
        # Resident-side variation of the departure contract (the dataset's
        # arrival schedule is fixed and must not be modified): seeded per
        # window and seed so paired methods see the same contract.
        draw = np.random.default_rng([start, seed, 11])
        contract = HomeContract(ev_target_soc=float(draw.choice((.7, .8, .9))),
                                ev_deadlines=(int(draw.choice((29, 30, 31))),) + ((55,) if transitions >= 55 else ()))
    contract = contract or HomeContract(ev_deadlines=(31, 55) if transitions >= 55 else (31,))
    split_digest = _development_window(split, start, transitions, seed)
    with SIMULATION_RUN_LOCK:
        return _run_home(split, start, transitions, seed, scenario, method, topology, contract,
                         model_provider, allowed_actions, split_digest, capture_responses, response_policy,
                         onset_step, uncertainty_policy, tariff, bayes_policy, candidate_generation, workflow,
                         observation_noise, twin_mismatch, probe_magnitudes, handover, house,
                         plant_thermal_bias, decision_points, ablation)


def _run_home(split, start, transitions, seed, scenario, method, topology, contract, model_provider,
              allowed_actions, split_digest, capture_responses, response_policy, onset_step=DEFAULT_ONSET_STEP,
              uncertainty_policy='expected', tariff='flat', bayes_policy=None, candidate_generation='map',
              workflow=None, observation_noise=None, twin_mismatch=None, probe_magnitudes=None, handover=None,
              house=None, plant_thermal_bias=None, decision_points=('D1', 'D5'), ablation=None):
    ablation = ablation or dict(diagnosis_ablations=(), twin_sync=True, payload_ablation=None, gate_mode='flag')
    house = house or building_context(None)
    # Common violating-handover cohort (protocol draft section 2): before
    # handover['step'] every method dispatches the shared pre-handover
    # controller's recorded commands, so all methods take over from the same
    # plant state (checked by digest). Diagnosis still observes the shared prefix.
    if handover is not None:
        if (set(handover) != {'step', 'actions', 'state_digest', 'source'}
                or type(handover['step']) is not int or not onset_step <= handover['step'] < transitions
                or len(handover['actions']) != handover['step']):
            raise ValueError('Invalid handover specification')
    intervention = dict(json.loads((ROOT / INTERVENTION_CONFIG).read_text()), **(workflow or {}))
    episode = uuid4().hex  # Opaque; scenario names never enter model requests.
    env = make_environment(dict(configuration(), **house['config_overrides'], simulation_start_time_step=start,
                                simulation_end_time_step=start + transitions + 1, random_seed=seed))
    rows, decisions = [], []
    contracts = [asdict(contract)]
    thermal_hook = None
    try:
        observations, _ = env.reset(seed=seed)
        if plant_thermal_bias:
            plant_building, = env.buildings
            thermal_hook = install_thermal_mismatch(plant_building, 0, float(plant_thermal_bias))
        # Controller sensor model (robustness conditions). Scoring always uses
        # the true measurements; noise is seeded per (seed, window).
        # Common random numbers (fix 2026-12-04): one stream per (seed, window,
        # observation boundary, channel), so every method sees the same sensor
        # noise and missing-response draws whatever else it consumes.
        true_opening = observe_home(env, observations, start=start)
        opening = corrupt(true_opening, noise_stream(seed, start, 0, NOISE_SENSOR), observation_noise)
        # Opt-in controller-side state estimator: the controller plans from the filtered
        # temperature; diagnosis evidence keeps the raw readings (observation_filter.py).
        temperature_filter = None
        if ablation.get('observation_filter'):
            from hems_sim.simulation.observation_filter import TemperatureFilter
            temperature_filter = TemperatureFilter(ablation['observation_filter'])
            temperature_filter.start(opening.temperature_c)  # active once the controller takes over
        reference = ReferenceTwin(house['twin_manifest'])
        thermal = RecurrentThermalTwin(reference, start)
        twin = HomeTwin(thermal)
        if twin_mismatch:
            # Model error in the Twin only; the plant is unchanged.
            twin.nominal = deepcopy(twin.nominal)
            for key, factor in twin_mismatch.items():
                if key == 'hvac_power':
                    for device in ('hvac_heating', 'hvac_cooling'):
                        twin.nominal[device]['nominal_power'] *= factor
                elif key == 'ev_conversion':
                    twin.ev_conversion *= factor
                elif key == 'battery_efficiency':
                    curve = [list(point) for point in twin.nominal['stationary_battery']['power_efficiency_curve']]
                    twin.nominal['stationary_battery']['power_efficiency_curve'] = [[x, min(1., y * factor)] for x, y in curve]
        diagnosis = HomeDiagnosis(episode, start, response_policy=response_policy,
                                  scm_policy=intervention.get('scm_policy'),
                                  bayes_policy=bayes_policy if method == 'bayesian_diagnosis' else None,
                                  ablations=ablation['diagnosis_ablations'],
                                  reference=reference_engine(method, ablation.get('reference_policy'),
                                                             ablation.get('afdd_agent')))
        log_path = ROOT / 'outputs/home_dispatch' / (episode + '.sqlite')
        log_path.parent.mkdir(parents=True, exist_ok=True)
        dispatch_log = ExecutionLog(log_path)
        nominal = twin.nominal
        handover_violated = False
        previous_public_temperature = None
        probes_used = 0
        adaptive = AdaptiveModel() if method == 'adaptive_model' else None
        plan_settings = json.loads((ROOT / PLAN_CONFIG).read_text())['plan'] if method in HORIZON_METHODS else None
        upahem_actors, paper_trace = {}, []
        if method == 'la_upahem':
            from hems_sim.controllers.whole_home_baselines import load_upahem_actor
            index_path = ROOT / UPAHEM_ACTORS_PATH
            if not index_path.exists():
                raise ValueError('la_upahem needs trained actors; run scripts/simulation/train_la_upahem_home.py')
            entries = json.loads(index_path.read_text())['houses'].get(house['building'])
            if not entries:
                raise ValueError('la_upahem has no trained actor for ' + house['building'])
            for name, entry in entries.items():
                policy, _ = load_upahem_actor(ROOT / entry['path'])
                upahem_actors[tuple(entry['band'])] = (name, policy)
        active_plan = None  # committed conditional plan (full_conditional only)
        plan_stats = dict(issued=0, committed_steps=0, replans=Counter())
        probe_policy = json.loads((ROOT / PROBE_POLICY_CONFIG).read_text())['probe_policy']
        if probe_magnitudes is not None:
            # Calibration of a candidate probe policy only; bounded per device.
            if set(probe_magnitudes) - {'hvac', 'battery', 'ev'} or not all(
                    0 < float(v) <= 1 for v in probe_magnitudes.values()):
                raise ValueError('Invalid probe magnitudes')
            probe_policy = dict(probe_policy, maximum_normalized_command_change=dict(
                probe_policy['maximum_normalized_command_change'], **probe_magnitudes))
        candidates = ()
        injection_status = 'not_requested'
        comfort_handler = ablation.get('comfort_handler')
        residuals = deque(maxlen=comfort_handler['window']) if comfort_handler else None
        nominal_charger_power = None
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
            for offset, mechanism, factor in LATE_RECIPES.get(scenario, ()):
                if local == onset_step + offset:
                    building, = env.buildings
                    charger, = building.electric_vehicle_chargers
                    inject(building, charger, mechanism, factor, local)
            if scenario in INTERMITTENT and local >= onset_step:
                building, = env.buildings
                charger, = building.electric_vehicle_chargers
                if nominal_charger_power is None:
                    nominal_charger_power = charger.max_charging_power
                mechanism, factor = INTERMITTENT[scenario]
                charger.max_charging_power = nominal_charger_power * (
                    factor if intermittent_active(scenario, local, onset_step) else 1.)
                injection_status = 'applied'
            scored = local >= 14
            if local == (14 if handover is None else handover['step']):
                handover_violated = contract.comfort_loss(true_opening.temperature_c) > 1e-5
            if handover is not None and local == handover['step']:
                state = state_digest(true_opening)
                if state != handover['state_digest']:
                    raise RuntimeError('Handover state differs from the shared pre-handover run')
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
            # Tariff look-ahead uses only the PUBLISHED schedule for upcoming hour
            # labels (no data rows, no forecasts): EV cheapest-hours scheduling and
            # a battery shadow price. Off unless the workflow enables it.
            hour_prices = ([declared_price(tariff, (int(hour_label) - 1 + k) % 24 + 1) for k in range(24)]
                           if intervention.get('tariff_lookahead') else None)
            fallback, selection, solver = None, None, None
            # Gate accounting (fix 2026-12-04): what actually happened to the proposal.
            # model_fallback / planner_infeasible / rejected_selection run the best-effort
            # fallback; blocked_physical replaces the action with hold; flagged_service is
            # dispatched unchanged as best effort; scenario = injected delivery fault.
            gate = []
            candidates = ()
            checked = None
            # Noise-aware planning band (identity unless a comfort handler is enabled).
            plan_contract, handler_record = planning_contract(contract, residuals or (), comfort_handler)
            if (temperature_filter is not None and temperature_filter.config['margin_k'] > 0
                    and local >= (14 if handover is None else handover['step'])):
                # Chance-constraint margin from the filter's own uncertainty (relaxed below,
                # like the comfort handler, if it leaves no feasible candidate).
                margin = min(temperature_filter.config['margin_k'] * temperature_filter.uncertainty(),
                             temperature_filter.config['margin_cap_c'])
                low, high = plan_contract.comfort_low_c + margin, plan_contract.comfort_high_c - margin
                if high - low < .1:
                    centre = (plan_contract.comfort_low_c + plan_contract.comfort_high_c) / 2
                    low, high = centre - .05, centre + .05
                if margin > 0:
                    plan_contract = replace(plan_contract, comfort_low_c=low, comfort_high_c=high)
            action = HomeAction()
            selected_hypothesis = HomeHypothesis()
            decision = dict(step=opening.step, local_step=local, preference_version=contract.version,
                            price=price, tariff=tariff,
                            forecast={'issue_step': opening.step, 'source_step': opening.meter_source_step,
                                      'pv_kwh': pv, 'load_kwh': load, 'method': 'last_completed_interval'},
                            diagnosis=None, candidate_rank=[], candidates=[], model_events=[])
            # Diagnostic counterfactual response predictions are made BEFORE
            # dispatch and scored only when the completed meters arrive.
            continuing = False
            horizon_sequences = None
            prefix = handover is not None and local < handover['step']
            if prefix:
                # Shared pre-handover controller: identical commands for every method.
                continuing = True
                action = HomeAction(**handover['actions'][local])
                selection, solver = 'handover_prefix', None
                decision['handover_prefix'] = True
                decision['diagnosis'] = diagnosis.latest
            elif scored and active_plan is not None:
                # Next committed step only if every condition holds; otherwise
                # the plan stops and the controller replans this hour.
                reason = None
                position = active_plan['next']
                latest = diagnosis.latest or {}
                weights = diagnosis.ranking_weights()
                if position >= len(active_plan['actions']):
                    reason = 'completed'
                elif dispatch_log.status(active_plan['last_key']) != 'verified':
                    reason = 'previous_step_not_verified'
                elif contract.version != active_plan['contract_version']:
                    reason = 'contract_changed'
                elif HYPOTHESES[int(np.argmax(weights))].name != active_plan['hypothesis'] \
                        or latest.get('status') != active_plan['diagnosis_status']:
                    reason = 'diagnosis_changed'
                elif not preconditions_hold(opening, active_plan['states'][position - 1],
                                            temperature_tolerance_c=plan_settings['temperature_tolerance_c'],
                                            soc_tolerance=plan_settings['soc_tolerance']):
                    reason = 'precondition_failed'
                else:
                    planned = active_plan['actions'][position]
                    hypothesis = next(h for h in HYPOTHESES if h.name == active_plan['hypothesis'])
                    check = twin.predict(opening, planned, hypothesis, pv_kwh=pv, load_kwh=load)
                    # RESCHEDULE precondition: a fresh validated schedule under the
                    # confirmed contract; the step must meet its EV progress floor.
                    _, fresh = schedule_candidates(twin, opening, contract, local_step=local, hypothesis=hypothesis,
                        pv_kwh=pv, load_kwh=load, import_price=price, allowed_actions=allowed_actions,
                        hour_prices=hour_prices)
                    ev_minimum = fresh['ev_minimum_kwh']
                    if local + 1 in contract.ev_deadlines:
                        ev_minimum = max(ev_minimum, contract.ev_target_soc * nominal['ev_battery']['capacity'])
                    reason = admit(opening, planned, check, contract, nominal, ev_minimum_kwh=ev_minimum,
                                   allowed_actions=allowed_actions) or None
                    if reason is None:
                        continuing = True
                        action, selected_hypothesis = planned, hypothesis
                        selection = f"{active_plan['plan'].plan_id}:{active_plan['plan'].steps[position].step_id}"
                        solver = {'ev_minimum_kwh': ev_minimum, 'status': 'committed_plan_step'}
                        decision['diagnosis'] = latest
                        decision['plan_step'] = dict(plan_id=active_plan['plan'].plan_id, position=position)
                        plan_stats['committed_steps'] += 1
                    else:
                        reason = 'step_not_admitted:' + reason
                if not continuing:
                    plan_stats['replans'][reason.split(':')[0]] += 1
                    decision['plan_stopped'] = reason
                    active_plan = None
            if prefix:
                pass
            elif scored and method in ('rule_based', 'rule_based_tuned'):
                due = next((t for t in contract.ev_deadlines if t > local), transitions)
                public = {TEMPERATURE: opening.temperature_c, OUTDOOR: dict(opening.thermal_features)[OUTDOOR],
                          CONNECTED: float(opening.ev_connected), EV_SOC: opening.ev_soc}
                rules = dict(temperature_target_c=(contract.comfort_low_c + contract.comfort_high_c) / 2,
                             occupied_band_c=(contract.comfort_low_c, contract.comfort_high_c),
                             ev_target_soc=contract.ev_target_soc, ev_departure_step=start + due)
                names = dict(hvac=HVAC, battery=STORAGE, ev=CHARGER)
                gains = {}
                if method == 'rule_based_tuned':
                    # One definition everywhere (fix 2026-12-04): 'rule_based' keeps the v1
                    # project rules on every house; 'rule_based_tuned' uses the per-house
                    # re-fitted gains where a house calibration exists, else rule_baseline_v2.
                    tuned = intervention.get('rule_gains') or json.loads((ROOT / RULE_TUNED_CONFIG).read_text())['gains']
                    gains = dict(hvac_gain=tuned['hvac_gain'], outdoor_gain=tuned['outdoor_gain'],
                                 derivative_gain=tuned.get('derivative_gain', 0.),
                                 previous_temperature=previous_public_temperature)
                command = decide(start + local, public, rules,
                                 allowed_actions={names[key] for key in allowed_actions}, **gains)
                action = HomeAction(command[HVAC], command[STORAGE], command[CHARGER])
                selection = 'rule_based'
            elif scored and method in PAPER_CONTROLLERS:
                from hems_sim.controllers.whole_home_baselines import makroum_ev_command, upahem_command
                due = next((t for t in contract.ev_deadlines if t > local), None)
                ev_capacity = nominal['ev_battery']['capacity']
                outdoor = dict(opening.thermal_features)[OUTDOOR]
                public = {TEMPERATURE: opening.temperature_c, OUTDOOR: outdoor,
                          CONNECTED: float(opening.ev_connected), EV_SOC: opening.ev_soc}
                rules = dict(temperature_target_c=(contract.comfort_low_c + contract.comfort_high_c) / 2,
                             occupied_band_c=(contract.comfort_low_c, contract.comfort_high_c),
                             ev_target_soc=contract.ev_target_soc, ev_departure_step=start + (due or transitions))
                rule = decide(start + local, public, rules, allowed_actions={HVAC, CHARGER})
                if method == 'el_makroum':
                    prices = [declared_price(tariff, (int(hour_label) - 1 + k) % 24 + 1) for k in range(24)]
                    ev, window = makroum_ev_command(
                        local=local, ev_connected=opening.ev_connected, ev_energy_kwh=opening.ev_soc * ev_capacity,
                        target_kwh=contract.ev_target_soc * ev_capacity, deadline_local=due,
                        ev_kw=nominal['ev_charger']['max_charging_power'], efficiency=twin.ev_conversion,
                        hour_prices=prices)
                    action = HomeAction(rule[HVAC] if 'hvac' in allowed_actions else 0., 0.,
                                        ev if 'ev' in allowed_actions else 0.)
                    paper_trace.append(dict(local=local, window=window))
                else:
                    band = (contract.comfort_low_c, contract.comfort_high_c)
                    name, policy = upahem_actors.get(band) or next(iter(upahem_actors.values()))
                    battery = nominal['stationary_battery']
                    hvac, storage = upahem_command(policy, temperature_c=opening.temperature_c, outdoor_c=outdoor,
                                                   battery_soc=opening.battery_soc, price=price, band=band,
                                                   battery_kwh=battery['capacity'], battery_kw=battery['nominal_power'])
                    action = HomeAction(hvac if 'hvac' in allowed_actions else 0.,
                                        storage if 'battery' in allowed_actions else 0.,
                                        rule[CHARGER] if 'ev' in allowed_actions else 0.)
                    # Adapter fix (audit 2026-12-05): the actor's storage guard ignores the
                    # capacity-power curve and conversion losses, so near-full or near-empty
                    # requests are a saturating transfer the Twin cannot predict. The
                    # paper's environment clips such requests; previously the physical
                    # gate replaced the WHOLE command by an idle hold (HVAC and EV off).
                    # Only the saturating storage part is dropped; HVAC and EV are kept.
                    battery_clipped = False
                    if action.battery:
                        check = twin.predict(opening, action, HomeHypothesis(), pv_kwh=pv, load_kwh=load)
                        if not check.supported and twin.predict(opening, replace(action, battery=0.), HomeHypothesis(),
                                                                pv_kwh=pv, load_kwh=load).supported:
                            action, battery_clipped = replace(action, battery=0.), True
                    paper_trace.append(dict(local=local, actor=name, actor_band=list(policy.band),
                                            band_matched=tuple(policy.band) == band, battery_clipped=battery_clipped))
                selection = method
            elif scored and method == 'shared_fallback':
                options = thermal_actions(twin, opening, contract, HomeHypothesis()) if 'hvac' in allowed_actions else {}
                hvac = min(options, key=lambda a: (contract.comfort_loss(options[a]), abs(a))) if options else 0.
                ev = (1. if 'ev' in allowed_actions and opening.ev_connected and opening.ev_soc < contract.ev_target_soc else 0.)
                action = HomeAction(hvac, 0., ev)
                selection = 'shared_fallback'
                decision['diagnosis'] = {'status': 'disabled_by_method'}
            elif scored and method == 'direct_llm':
                # P8.7 (2026-12-06): the model itself chooses the normalized commands from the same
                # public information (no optimizer candidates); the gate below is unchanged.
                from hems_sim.controllers import direct_home
                decision['diagnosis'] = diagnosis.latest
                latest = diagnosis.latest or {}
                options = thermal_actions(twin, opening, contract, HomeHypothesis()) if 'hvac' in allowed_actions else {}
                best_hvac = min(options, key=lambda a: (contract.comfort_loss(options[a]), abs(a))) if options else 0.
                best_effort = (best_hvac, 0., 1. if 'ev' in allowed_actions and opening.ev_connected
                               and opening.ev_soc < contract.ev_target_soc else 0.)
                response = [(a, twin.predict(opening, HomeAction(a, 0., 0.), HomeHypothesis(), pv_kwh=pv,
                                             load_kwh=load).temperature_c) for a in direct_home.HVAC_GRID] \
                    if 'hvac' in allowed_actions else []
                ev_full = twin.predict(opening, HomeAction(0., 0., 1.), HomeHypothesis(), pv_kwh=pv, load_kwh=load)
                prices = hour_prices or [declared_price(tariff, (int(hour_label) - 1 + k) % 24 + 1) for k in range(24)]
                request = direct_home.build_request(
                    opening=opening, contract=contract, local=local, transitions=transitions, prices=prices,
                    pv_kwh=pv, load_kwh=load, outdoor_c=dict(opening.thermal_features)[OUTDOOR],
                    allowed_actions=allowed_actions, nominal=nominal,
                    ev_capacity_kwh=nominal['ev_battery']['capacity'], thermal_response=response,
                    ev_energy_per_hour_kwh=max(0., ev_full.ev_kwh - opening.ev_soc * nominal['ev_battery']['capacity'])
                    if opening.ev_connected else 0.,
                    diagnosis=({'status': 'withheld'} if ablation['payload_ablation'] == 'no_diagnosis' else
                               dict(status=latest.get('status'), causes=list(latest.get('causes') or ()))))
                commands, event = direct_home.decide(
                    request, model_provider or direct_home.scripted_provider(best_effort), allowed_actions)
                decision['model_events'] = [event]
                selection = 'direct_llm'
                if commands is None:
                    fallback = 'direct_' + event['status']
                    gate.append('model_fallback:' + fallback)
                    action = HomeAction(*best_effort)
                    decision['requires_clarification'] = True
                else:
                    action = HomeAction(*commands)
            elif scored and not continuing:
                free = method in ('diagnosis_free', 'optimizer_only', 'oracle_witness', 'adaptive_model')
                rank_hypotheses = HYPOTHESES
                probabilities = diagnosis.ranking_weights(diagnosis_free=free)
                selected_hypothesis = HYPOTHESES[int(np.argmax(probabilities))]
                decision['diagnosis'] = diagnosis.latest if not free else {'status': 'disabled_by_method'}
                if method == 'adaptive_model':
                    # Non-causal competitor: plan and rank with the re-fitted point model.
                    selected_hypothesis = adaptive.hypothesis()
                    rank_hypotheses, probabilities = (selected_hypothesis,), (1.,)
                    decision['diagnosis'] = adaptive.snapshot()
                if method == 'oracle_witness':
                    selected_hypothesis = oracle_hypothesis(scenario, local, onset_step)
                    rank_hypotheses, probabilities = (selected_hypothesis,), (1.,)
                    decision['diagnosis'] = {'status': 'evaluator_truth'}
                candidates, solver = schedule_candidates(twin, opening, plan_contract, local_step=local,
                    hypothesis=selected_hypothesis, pv_kwh=pv, load_kwh=load, import_price=price,
                    allowed_actions=allowed_actions, hour_prices=hour_prices)
                if handler_record is not None:
                    decision['comfort_handler'] = dict(handler_record)
                    if not candidates and plan_contract is not contract:
                        # Graceful degradation: nothing meets the tightened band, so plan
                        # against the confirmed band as without the handler.
                        plan_contract = contract
                        decision['comfort_handler']['relaxed'] = True
                        candidates, solver = schedule_candidates(twin, opening, contract, local_step=local,
                            hypothesis=selected_hypothesis, pv_kwh=pv, load_kwh=load, import_price=price,
                            allowed_actions=allowed_actions, hour_prices=hour_prices)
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
                            allowed_actions=allowed_actions, hour_prices=hour_prices)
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
                        ranking, scores = rank_home_candidates(twin, opening, candidates, plan_contract, rank_hypotheses,
                            probabilities, pv_kwh=pv, load_kwh=load, price=price,
                            ev_minimum_kwh=solver['ev_minimum_kwh'], robust=uncertain,
                            tolerances=intervention.get('ranking_tolerances'),
                            battery_value=solver.get('battery_value', 0.))
                        decision['ranking_aggregation'] = 'robust' if uncertain else 'expected'
                        if method in HORIZON_METHODS:
                            # K-hour look-ahead over bounded continuations of each
                            # admitted first-hour candidate, under the belief.
                            steps = min(plan_settings['steps'], transitions - local)
                            horizon_prices = (hour_prices or [price] * 24)[:steps]
                            horizon = rank_sequences(twin, opening, candidates, plan_contract, rank_hypotheses,
                                probabilities, steps=steps, local_step=local, pv_kwh=pv, load_kwh=load,
                                prices=horizon_prices, ev_minimum_kwh=solver['ev_minimum_kwh'], robust=uncertain,
                                battery_value=solver.get('battery_value', 0.),
                                follow_levels=tuple(plan_settings['follow_hvac_levels']))
                            if horizon is not None:
                                ranking, horizon_scores, horizon_sequences = horizon
                                decision['horizon'] = dict(steps=steps, ranking=list(ranking),
                                                           scores={k: list(v) for k, v in horizon_scores.items()})
                    decision.update(candidate_rank=list(ranking), candidate_scores=scores)
                    selection = ranking[0]
                    if method != 'optimizer_only':
                        evidence = sha256(json.dumps(asdict(opening), sort_keys=True).encode()).hexdigest()
                        # Actual public diagnosis/ranking is in the role payload.
                        # Candidates with identical commands are merged (first in
                        # ranking order is kept), so the top-ranked one is always offered.
                        shown = horizon_scores if horizon_sequences else scores
                        offered, seen = [], set()
                        by_id = {c['candidate_id']: c for c in decision['candidates']}
                        for name in ranking:
                            command = tuple(sorted(by_id[name]['action'].items()))
                            if command not in seen:
                                seen.add(command)
                                offered.append(name)
                        decision['offered'] = offered
                        # Recorded only (P7.9 replay labels, 2026-12-06): the deterministic fallback
                        # this hour dispatches if a route keeps the schedule or abstains. Same rule as
                        # the fallback below; it does not change any dispatch.
                        keep = thermal_actions(twin, opening, plan_contract, selected_hypothesis) \
                            if 'hvac' in allowed_actions else {}
                        decision['fallback_action'] = asdict(HomeAction(
                            min(keep, key=lambda a: (plan_contract.comfort_loss(keep[a]), abs(a))) if keep else 0., 0.,
                            1. if 'ev' in allowed_actions and opening.ev_connected
                            and opening.ev_soc < contract.ev_target_soc else 0.))
                        snapshot = HomeDecisionSnapshot(opening.step, contract.version,
                            ((TEMPERATURE, opening.temperature_c), ('electrical_storage_soc', opening.battery_soc),
                             (EV_SOC, opening.ev_soc), (CONNECTED, float(opening.ev_connected))), (evidence,),
                            json.dumps(public_value(dict(
                                {'contract': asdict(contract),
                                 'diagnosis': ({'status': 'withheld'} if ablation['payload_ablation'] == 'no_diagnosis'
                                               else decision['diagnosis']),
                                 'twin_ranking': offered, 'candidate_outcomes': [by_id[name] for name in offered]},
                                # The no-Twin ablation receives no Twin scores or objective.
                                **({'objective': D5_OBJECTIVE,
                                    'candidate_scores': {name: dict(zip(SCORE_FIELDS, shown[name])) for name in offered}}
                                   if shown else {}))),
                                       sort_keys=True, allow_nan=False))
                        use_d2 = 'D2' in decision_points and not free
                        def scripted(_prompt, body):
                            request = json.loads(body)
                            choice = {'D1': 'diagnose' if use_d2 else 'replan',
                                      'D2': 'query_belief'}.get(request['point'], ranking[0])
                            return ModelReply(json.dumps({'request_id': request['request_id'], 'choice': choice}),
                                              'scripted-home-development')
                        provider = model_provider or scripted
                        def diagnostic_tool(choice, latest=dict(decision['diagnosis'] or {}), step=opening.step):
                            # D2 tool (decision 2026-12-04): the SCM's current public disposition.
                            status = latest.get('status')
                            mapped = ('hypothesis' if status == 'hypothesis' else
                                      'unknown' if status == 'unknown' else 'abstain')
                            reason = 'scm_' + str(status)
                            return Diagnosis(mapped, reason, episode, step, 'home-scm-disposition',
                                             latest.get('evidence_id'), tuple(latest.get('causes') or ()),
                                             max(latest.get('probabilities') or [0.]))
                        routes = ('diagnose', 'replan', KEEP_SCHEDULE) if use_d2 else ('replan', KEEP_SCHEDULE)
                        tools = ('query_belief', 'abstain') if use_d2 else ()
                        result = coordinate(topology, snapshot, CandidateSet(routes, tools, tuple(offered)),
                                            {role: provider for role in ('coordinator', 'diagnosis', 'intervention')},
                                            call_budget=6, diagnostic_tool=diagnostic_tool if use_d2 else None,
                                            d2_abstention=ablation.get('d2_abstention') or 'fallback')
                        decision['model_events'] = [asdict(event) for event in result.events]
                        selection = result.proposal_id
                        if selection is None:
                            fallback = result.reason
                            gate.append('model_fallback:' + str(result.reason))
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
                            gate.append('rejected_selection:' + fallback)
                else:
                    fallback = solver['status']
                    gate.append('planner_infeasible:' + str(fallback))
                if fallback:
                    # Explicit best-effort deterministic fallback. It is NOT a
                    # feasible schedule and does not relax the confirmed band.
                    options = thermal_actions(twin, opening, plan_contract, selected_hypothesis) if 'hvac' in allowed_actions else {}
                    hvac = min(options, key=lambda a: (plan_contract.comfort_loss(options[a]), abs(a))) if options else 0.
                    ev = (1. if 'ev' in allowed_actions and opening.ev_connected and opening.ev_soc < contract.ev_target_soc else 0.)
                    action = HomeAction(hvac, 0., ev)
                    decision['requires_clarification'] = True
            if (scored and not prefix and method == 'full_active' and fallback is None and candidates
                    and local >= 15 and probes_used < probe_policy['maximum_probes_per_episode']):
                # Active diagnosis (RQ4): value-based selection of one approved,
                # one-device, one-hour probe; otherwise passive observation.
                weights = diagnosis.ranking_weights()
                support = [i for i, w in enumerate(weights) if w > 1e-3]
                belief = tuple(weights[i] / sum(weights[i] for i in support) for i in support)
                hyps = [HYPOTHESES[i] for i in support]
                outcomes_by_decision = []
                for candidate in candidates:
                    row = []
                    for h in hyps:
                        outcome = twin.predict(opening, candidate.action, h, pv_kwh=pv, load_kwh=load)
                        row.append((max(0., solver['ev_minimum_kwh'] - outcome.ev_kwh) if opening.ev_connected else 0.,
                                    contract.comfort_loss(outcome.temperature_c), max(outcome.grid_kwh, 0.) * price))
                    outcomes_by_decision.append(row)
                probe, probe_record = select_probe(
                    opening=opening, baseline=action, belief=belief, hypotheses=hyps,
                    decision_outcomes=outcomes_by_decision,
                    predict=lambda a, h: twin.predict(opening, a, h, pv_kwh=pv, load_kwh=load),
                    contract=contract, nominal=nominal, policy=probe_policy, used_probes=probes_used,
                    allowed_actions=allowed_actions, ev_minimum_kwh=solver['ev_minimum_kwh'],
                    scales=PROBE_SCALES, price=price)
                decision['probe'] = probe_record
                if probe is not None:
                    action = probe
                    probes_used += 1
            if scored and local >= onset_step and scenario in ('no_delivery', 'stale_plan'):
                fallback = 'no_delivery' if scenario == 'no_delivery' else 'stale_plan_rejected'
                action = HomeAction()  # Explicit rejected/undelivered interval.
                gate.append('scenario:' + fallback)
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
                    gate.append('blocked_physical:' + physical_reason)
                minimum = solver['ev_minimum_kwh'] if solver else opening.ev_soc * nominal['ev_battery']['capacity']
                if local + 1 in contract.ev_deadlines:
                    minimum = max(minimum, contract.ev_target_soc * nominal['ev_battery']['capacity'])
                service_reason = admit(opening, action, checked, contract, nominal, ev_minimum_kwh=minimum,
                                       allowed_actions=allowed_actions)
                if service_reason and ablation['gate_mode'] == 'block' and not fallback:
                    # Blocking gate: the proposal is replaced by the deterministic fallback
                    # (kept only if it passes the physical checks; else hold).
                    options = thermal_actions(twin, opening, contract, selected_hypothesis) if 'hvac' in allowed_actions else {}
                    hvac = min(options, key=lambda a: (contract.comfort_loss(options[a]), abs(a))) if options else 0.
                    ev = (1. if 'ev' in allowed_actions and opening.ev_connected and opening.ev_soc < contract.ev_target_soc else 0.)
                    candidate_action = HomeAction(hvac, 0., ev)
                    candidate_check = twin.predict(opening, candidate_action, selected_hypothesis, pv_kwh=pv, load_kwh=load)
                    if not admit_physical(opening, candidate_action, candidate_check, contract, nominal,
                                          allowed_actions=allowed_actions):
                        action, checked = candidate_action, candidate_check
                    else:
                        action = HomeAction()
                        checked = twin.predict(opening, action, selected_hypothesis, pv_kwh=pv, load_kwh=load)
                    gate.append('blocked_service:' + service_reason)
                    fallback = 'blocked_service:' + service_reason
                    service_reason = admit(opening, action, checked, contract, nominal, ev_minimum_kwh=minimum,
                                           allowed_actions=allowed_actions)
                if service_reason:
                    gate.append('flagged_service:' + service_reason)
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
                if continuing and not prefix and fallback:
                    # A delivery/physical fallback overrides the committed step.
                    plan_stats['replans']['fallback'] += 1
                    decision['plan_stopped'] = 'fallback:' + str(fallback)
                    active_plan, continuing = None, False
                if continuing and not prefix:
                    plan, evidence = active_plan['plan'], active_plan['plan'].evidence_id
                elif (method == 'full_conditional' and fallback is None and selection is not None
                      and horizon_sequences and selection in horizon_sequences and len(horizon_sequences[selection][0]) > 1
                      and horizon_sequences[selection][0][0] == action):
                    # Commit a bounded conditional plan: each step dispatches only
                    # after the previous one is VERIFIED on measured outcomes; any
                    # failure, rejection or changed evidence stops it (REPLAN).
                    actions_planned, states_planned = horizon_sequences[selection]
                    count = len(actions_planned)
                    ids = [f's{i}' for i in range(count)]
                    plan = InterventionPlan(f'contract-{contract.version}:cutoff-{opening.step}:conditional', episode,
                        contract.version, evidence, opening.step, opening.step + count - 1,
                        tuple(Step(ids[i], Operation.RESCHEDULE, ids[i + 1] if i + 1 < count else Stop.VERIFY,
                                   Stop.REPLAN) for i in range(count)))
                    latest = diagnosis.latest or {}
                    active_plan = dict(plan=plan, actions=actions_planned, states=states_planned, next=1,
                                       hypothesis=selected_hypothesis.name, diagnosis_status=latest.get('status'),
                                       contract_version=contract.version, last_key=None)
                    plan_stats['issued'] += 1
                    decision['plan_issued'] = dict(plan_id=plan.plan_id, steps=count,
                                                   actions=[asdict(a) for a in actions_planned],
                                                   predicted=[asdict(x) for x in states_planned],
                                                   assumptions=list(HORIZON_ASSUMPTIONS))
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
                if active_plan is not None and plan is active_plan['plan']:
                    active_plan['last_key'] = dispatch_id
                    if continuing:
                        active_plan['next'] += 1
                observations, _, done, truncated, _ = delivery[0]
                payload_id = dispatch_log.payload_id(dispatch_id)
            else:
                if dispatch_log.claim(dispatch_id, payload_id, cutoff=opening.step) != 'claimed':
                    raise RuntimeError('Duplicate dispatch requires reconciliation')
                observations, _, done, truncated, _ = env.step([command])
                dispatch_log.acknowledge(dispatch_id, 'accepted')
            settled_true = observe_home(env, observations, start=start)
            settled = corrupt(settled_true, noise_stream(seed, start, local + 1, NOISE_SENSOR), observation_noise)
            if scenario in SENSOR_BIAS_C and local + 1 >= onset_step:
                settled = biased(settled, SENSOR_BIAS_C[scenario])
                injection_status = 'applied'
            # Retain one unexecuted sentinel interval so the last requested
            # action has a distinct settled observation boundary (no terminal
            # observation reused as if its clock had advanced).
            if truncated or done:
                raise RuntimeError('Unexpected episode termination')
            measured = dict(settled_true.meters)  # scoring uses true meters
            if residuals is not None and checked is not None and checked.temperature_c is not None                     and settled.temperature_c is not None:
                # Controller-side one-step error (what it can measure, noise included).
                residuals.append(float(settled.temperature_c - checked.temperature_c))
            if scored and method not in NO_DIAGNOSIS:
                mode = ('rule' if method == 'rule_diagnosis' else 'bayes' if method == 'bayesian_diagnosis'
                        else REFERENCE_DIAGNOSERS.get(method, 'scm'))
                evidence_settled = settled
                if observation_noise and (noise_stream(seed, start, local + 1, NOISE_MISSING).random()
                                          < observation_noise['missing_response_probability']):
                    evidence_settled = without_response_meters(settled)
                context = None
                if mode == 'afdd':
                    # Virtual model (Li et al.): the Twin's temperature driven by MEASURED HVAC energy.
                    meters = dict(evidence_settled.meters)
                    heat, cool = max(0., meters.get('heating_kwh', 0.)), max(0., meters.get('cooling_kwh', 0.))
                    heat, cool = (heat, 0.) if heat >= cool else (0., cool)
                    context = dict(contract=contract, action=action,
                                   virtual_temperature_c=thermal.predict(opening, heat, cool))
                diagnosis.update(opening, evidence_settled, predictions,
                                 battery_capacity_kwh=nominal['stationary_battery']['capacity'], mode=mode,
                                 context=context)
            # Learns from every dispatched hour, fallback hours included (fix 2026-12-04),
            # as the SCM does.
            if scored and method == 'adaptive_model':
                adaptive.update(twin, opening, action, settled, pv_kwh=pv, load_kwh=load,
                                battery_capacity_kwh=nominal['stationary_battery']['capacity'],
                                ev_capacity_kwh=nominal['ev_battery']['capacity'])
            settled_estimate = settled
            if temperature_filter is not None:
                # The controller reads indoor temperature twice (the observation and the
                # settled-temperature meter the Twin assimilates); fuse both, then plan and
                # sync the Twin from the estimate. Diagnosis keeps the raw `settled`.
                change = (checked.temperature_c - opening.temperature_c
                          if checked is not None and checked.temperature_c is not None else None)
                meters = dict(settled.meters)
                readings = [settled.temperature_c] + ([meters['settled_temperature_c']]
                                                      if 'settled_temperature_c' in meters else [])
                if local + 1 < (14 if handover is None else handover['step']):
                    # Simulator warm-up, before the controller takes over: the readings are
                    # passed through unchanged (they disagree by up to an hour of lag there,
                    # which is not sensor noise) and the filter just tracks the raw reading.
                    temperature_filter.start(settled.temperature_c)
                else:
                    estimate = temperature_filter.step(sum(readings) / len(readings), change, readings=readings)
                    settled_estimate = replace(settled, temperature_c=estimate, meters=tuple(
                        (key, estimate if key == 'settled_temperature_c' else value) for key, value in settled.meters))
            twin_settled = settled_estimate
            if not ablation['twin_sync'] and scored and predictions and predictions[0].temperature_c is not None:
                # Open-loop Twin: its thermal history takes its own nominal prediction
                # for the dispatched action, not the measured temperature.
                twin_settled = biased(settled, predictions[0].temperature_c - settled.temperature_c)
            replay_prediction = thermal.assimilate(opening, twin_settled)
            ev_shortfall = None
            if local + 1 in contract.ev_deadlines:
                if 'ev_end_soc' in measured:
                    ev_shortfall = max(0., (contract.ev_target_soc - measured['ev_end_soc']) * nominal['ev_battery']['capacity'])
            physical = (contract.battery_min_soc - 1e-5 <= settled_true.battery_soc <= contract.battery_max_soc + 1e-5
                        and (not settled_true.ev_connected or 0 <= settled_true.ev_soc <= 1.00001)
                        and (contract.import_limit_kw is None or measured['grid_kwh'] <= contract.import_limit_kw + 1e-5))
            row = dict(local_step=local, step=start + local, scored=scored, action=asdict(action),
                       opening=asdict(opening), settled=asdict(settled_true), fallback=fallback,
                       controller_settled=asdict(settled) if observation_noise or scenario in SENSOR_BIAS_C else None,
                       temperature_filter=temperature_filter.trace[-1] if temperature_filter is not None
                       and temperature_filter.trace else None,
                       comfort_degree_hours=contract.comfort_loss(measured['settled_temperature_c']),
                       ev_shortfall_kwh=ev_shortfall, physical_ok=physical, authority_ok=True,
                       grid_kwh=measured['grid_kwh'], price=price, energy_cost=max(measured['grid_kwh'], 0) * price,
                       thermal_prediction_c=predictions[0].temperature_c if predictions else None,
                       reconstructed_thermal_c=replay_prediction, elapsed_seconds=monotonic() - began)
            observed_ok = (physical and row['comfort_degree_hours'] <= 1e-5
                           and (local + 1 not in contract.ev_deadlines or
                                (ev_shortfall is not None and ev_shortfall <= EV_TOLERANCE_KWH)))
            if home_request is not None:
                # The executor verifies against the true settled meters; the
                # sensor model only degrades what the controller plans from.
                observed_status = verify_home(dispatch_log, dispatch_id, home_request, settled_true,
                                              ev_capacity_kwh=nominal['ev_battery']['capacity'])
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
            decision.update(selection=selection, solver=solver, fallback=fallback, gate=gate,
                            following_diagnosis=diagnosis.latest if scored and method not in NO_DIAGNOSIS
                            else (adaptive.snapshot() if adaptive else None))
            rows.append(row)
            if scored:
                decisions.append(decision)
            previous_public_temperature = opening.temperature_c
            opening = settled_estimate
            true_opening = settled_true
        metrics = summarize_observed(rows, contract, end_step=transitions, handover_violated=handover_violated)
        # Terminal-state credit: a finite episode must not reward emptying, or
        # penalize filling, the stationary battery. The net stored-energy change
        # over the scored hours is valued at the tariff's lowest declared price
        # (its replacement cost). Raw energy_cost is kept unchanged alongside.
        scored_rows = [row for row in rows if row['scored']]
        if scored_rows:
            capacity = nominal['stationary_battery']['capacity']
            first = rows.index(scored_rows[0])
            start_soc = rows[first - 1]['settled']['battery_soc'] if first else scored_rows[0]['opening']['battery_soc']
            change = (scored_rows[-1]['settled']['battery_soc'] - start_soc) * capacity  # true meters
            floor_price = min(declared_price(tariff, label) for label in range(1, 25))
            metrics['battery_energy_change_kwh'] = change
            metrics['terminal_credit_price'] = floor_price
            metrics['energy_cost_terminal_adjusted'] = metrics['energy_cost'] - floor_price * change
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
                    held_out_used=split == 'test', diagnostic_calibration='online_candidate' if response_policy else 'provisional',
                    building=house['building'], building_role=house['role'], climate=house['climate'],
                    ev_capacity_kwh=nominal['ev_battery']['capacity'], ev_tolerance_kwh=EV_TOLERANCE_KWH,
                    evaluator={'scenario': scenario, 'injection_status': injection_status, 'onset_step': onset_step,
                               'handover_step': None if handover is None else handover['step'],
                               'handover_source': None if handover is None else handover['source']},
                    uncertainty_policy=uncertainty_policy, tariff=tariff, probes_used=probes_used,
                    plan_settings=plan_settings,
                    paper_controller_trace=paper_trace or None,
                    paper_controller_fill=({'el_makroum': 'HVAC: v1 thermostat rules; battery idle',
                                            'la_upahem': 'EV: v1 charging rule'}.get(method)),
                    probe_magnitudes=probe_policy['maximum_normalized_command_change'] if method == 'full_active' else None,
                    plan_stats=dict(issued=plan_stats['issued'], committed_steps=plan_stats['committed_steps'],
                                    replans=dict(plan_stats['replans'])) if plan_settings else None,
                    observation_noise=observation_noise, twin_mismatch=twin_mismatch, candidate_generation=candidate_generation,
                    plant_thermal_bias=plant_thermal_bias, decision_points=list(decision_points),
                    ablation=dict({k: v for k, v in ablation.items() if k not in ('afdd_agent', 'reference_policy')},
                                  diagnosis_ablations=list(ablation['diagnosis_ablations']),
                                  afdd_agent=ablation.get('afdd_agent') is not None),
                    reference_policy_version=(ablation.get('reference_policy') or {}).get('version'),
                    intervention_config=intervention.get('version'),
                    bayes_policy_version=(bayes_policy or {}).get('version') if method == 'bayesian_diagnosis' else None,
                    limitations=['PV and fixed-load forecasts are persistence estimates',
                                 'PV/capacity/forecast root causes not identifiable in this response catalog',
                                 'EV conversion is a nominal approximation',
                                 'No active probes or calibrated multi-step intervention study',
                                 'Independent recoverability has not been assigned'])
    finally:
        if thermal_hook is not None:
            thermal_hook.remove()
        env.close()
