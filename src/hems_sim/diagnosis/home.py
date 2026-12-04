"""Development joint response model over public whole-home meter evidence.

The graph binding, dependent joint filter and evidence deduplication are shared
with the core SCM. Numerical priors/scales are explicitly provisional; outputs
are hypotheses, not calibrated causal identifications. PV/weather/capacity and
unexcited devices retain unknown/confounded status instead of invented labels.
"""
from dataclasses import asdict
from hashlib import sha256
from math import isfinite
import json

from hems_sim.twins.home import HomeHypothesis
from .dependent_inference import ContextModel, DependentInference, JointParameters, EvidenceItem, JointEvidence
from .joint_filter import EvidenceStamp, JointState, StateSpace
from .graph_metadata import load_graph


HYPOTHESES = (
    HomeHypothesis(),
    HomeHypothesis('heating-half', ('heating_capacity',), heating_scale=.5),
    HomeHypothesis('cooling-half', ('cooling_capacity',), cooling_scale=.5),
    HomeHypothesis('ev-half', ('ev_power',), ev_power_scale=.5),
    HomeHypothesis('battery-discharge-quarter', ('battery_discharge',), battery_discharge_scale=.25),
    HomeHypothesis('battery-efficiency-loss', ('battery_efficiency',), battery_efficiency_scale=.8),
    HomeHypothesis('thermal-offset', ('thermal_model_mismatch',), thermal_offset_c=1.),
    HomeHypothesis('heat-and-ev', ('heating_capacity', 'ev_power'), heating_scale=.5, ev_power_scale=.5),
    HomeHypothesis('cool-and-battery', ('cooling_capacity', 'battery_efficiency'), cooling_scale=.5,
                   battery_efficiency_scale=.8),
)
VERSION = 'home-response-provisional-v1'
# Provisional defaults that reproduce every receipt recorded before 2026-11-30.
DEFAULT_SCM_POLICY = dict(scale_multiplier=1., unknown_log_weight=-12., minimum_probability=.59, minimum_margin=.1)
CONTEXT = 'hourly-home-public-meters'
# Development error scales in C and kWh; not a frozen research calibration.
SCALES = {'temperature_c': .05, 'heating_kwh': .02, 'cooling_kwh': .02,
          'ev_grid_kwh': .05, 'battery_terminal_kwh': .02, 'battery_kwh': .03}


class HomeDiagnosis:
    def __init__(self, episode, start, *, response_policy=None, bayes_policy=None, scm_policy=None, ablations=(),
                 reference=None):
        self.response_policy = response_policy
        # Reference-paper diagnoser (approved 2026-12-04): an object from
        # diagnosis.reference_baselines (DiagnosticBN, EECL or AgenticFDD); used by modes
        # 'dbn', 'eecl' and 'afdd'. It never touches the SCM filter state.
        self.reference = reference
        self._reference_probabilities = None
        # Ablations approved 2026-12-04: 'no_abstention' (no unknown state, no abstention
        # threshold: always the MAP known cause) and 'no_confounded' (no interventional
        # equivalence status; an ambiguous winner is a plain abstention).
        self.ablations = frozenset(ablations)
        if self.ablations - {'no_abstention', 'no_confounded'}:
            raise ValueError('Unknown diagnosis ablation')
        # Development-calibrated SCM disposition (scripts/simulation/calibrate_scm_policy.py).
        self.scm_policy = dict(DEFAULT_SCM_POLICY, **(scm_policy or {}))
        if (self.scm_policy['scale_multiplier'] <= 0 or self.scm_policy['unknown_log_weight'] > 0
                or not 0 < self.scm_policy['minimum_probability'] <= 1 or not 0 <= self.scm_policy['minimum_margin'] < 1):
            raise ValueError('Invalid SCM disposition policy')
        self.bayes_policy = bayes_policy
        self._bayes_probabilities = None
        if bayes_policy is not None:
            from .bayes_baseline import validate_policy as validate_bayes
            names = tuple(h.name for h in HYPOTHESES)
            validate_bayes(bayes_policy, tuple(bayes_policy['states']))
            if not set(bayes_policy['states']) <= set(names):
                raise ValueError('Bayesian baseline states must be catalogue hypotheses')
        if response_policy is not None:
            from .home_online import validate_policy
            validate_policy(response_policy, tuple(h.name for h in HYPOTHESES if h.name != 'thermal-offset'))
        space = StateSpace(load_graph().sha256, tuple(JointState(h.name, h.causes) for h in HYPOTHESES)
                           + (JointState('unknown', unmodeled=True),))
        count = len(space.states)
        # A declared small switching mass permits abrupt changes after nominal
        # evidence; this is a development assumption, not learned persistence.
        transition = tuple(tuple((j, .98 * (i == j) + .02 / count) for j in range(count)) for i in range(count))
        context = ContextModel(CONTEXT, transition, (VERSION,))
        self.inference = DependentInference(JointParameters(VERSION, space,
            (.9,) + (.1 / (count - 1),) * (count - 1), (context,)))
        self.state = self.inference.initialize(episode_id=episode, start_step=start, context_id=CONTEXT)
        self._consumed_intervals = set()
        self.latest = dict(status='abstain', reason='no_completed_response', probabilities=list(self.state.belief.probabilities))

    def update(self, opening, settled, predictions, *, battery_capacity_kwh, mode='scm', context=None):
        if mode not in ('scm', 'rule', 'bayes', 'dbn', 'eecl', 'afdd'):
            raise ValueError('Unsupported diagnostic mode')
        if (settled.step != opening.step + 1 or settled.meter_source_step != opening.step
                or opening.step < self.state.episode_start or opening.step in self._consumed_intervals
                or settled.step < self.state.belief.step):
            raise ValueError('Diagnostic evidence must be consecutive, fresh and unconsumed')
        if (type(battery_capacity_kwh) not in (int, float) or not isfinite(battery_capacity_kwh)
                or battery_capacity_kwh <= 0):
            raise ValueError('Expected a finite positive nominal battery capacity')
        predictions = tuple(predictions)
        if len(predictions) != len(HYPOTHESES):
            raise ValueError('Expected one ordered prediction per hypothesis')
        meters = dict(settled.meters)
        required = ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh')
        reason = None
        if not all(key in meters for key in required):
            reason = 'missing_response_meters'
        elif any(not prediction.supported or
                 not all(isfinite(getattr(prediction, key)) for key in SCALES)
                 for prediction in predictions):
            reason = 'unsupported_response_predictions'
        if reason:
            self.latest = dict(status='abstain', reason=reason, causes=[],
                               probabilities=list(self.state.belief.probabilities),
                               source_step=opening.step, available_at=settled.step,
                               calibration_status='not_calibrated_for_final_evaluation')
            return self.latest
        while self.state.belief.step < settled.step:
            self.state = self.inference.advance(self.state, next_context_id=CONTEXT)
        if self.state.belief.step != settled.step:
            raise ValueError('Stale diagnostic evidence')
        observed = dict(temperature_c=settled.temperature_c,
                        battery_kwh=settled.battery_soc * battery_capacity_kwh,
                        **{key: meters[key] for key in ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh')})
        scales = self.response_policy['parameters']['scales'] if self.response_policy else {
            key: value * self.scm_policy['scale_multiplier'] for key, value in SCALES.items()}
        losses = [sum(((getattr(prediction, key) - value) / scales[key]) ** 2
                      for key, value in observed.items()) / 2 for prediction in predictions]
        best = min(losses)
        # Broad unmodeled alternative prevents forcing an arbitrary known cause
        # when all mechanisms fail. Each interval is one grouped evidence block.
        unknown_weight = -1e6 if 'no_abstention' in self.ablations else float(self.scm_policy['unknown_log_weight'])
        log_weights = tuple(-min(loss, 1e6) for loss in losses) + (unknown_weight,)
        if mode == 'rule':
            eligible = [index for index, loss in enumerate(losses) if loss <= 4.5]
            weights = tuple(float(i in eligible) for i in range(len(losses))) + (float(not eligible),)
            log_weights = tuple(0. if value else None for value in weights)
        if mode == 'bayes':
            return self._bayes_update(opening, settled, predictions, observed)
        if mode in ('dbn', 'eecl', 'afdd'):
            if self.reference is None:
                raise ValueError('Reference diagnoser mode needs its fitted policy')
            expected = {key: getattr(predictions[0], key) for key in SCALES}  # nominal, dispatched action
            result = self.reference.update(observed, expected, **(context or {}))
            self._consumed_intervals.add(opening.step)
            self._reference_probabilities = tuple(result['probabilities'])
            self.latest = dict(result, source_step=opening.step, available_at=settled.step,
                               calibration_status='fit_split_reference_method')
            return self.latest
        source = sha256(json.dumps(asdict(settled), sort_keys=True).encode()).hexdigest()
        item = EvidenceItem(self.state.episode_id, EvidenceStamp(source, settled.step),
                            (f'home-meters:{opening.step}',), opening.step)
        block = JointEvidence(self.state.episode_id, self.inference.parameter_id, CONTEXT,
                              settled.step, VERSION, (item,), log_weights=log_weights)
        result = self.inference.condition(self.state, block)
        self.state = result.state
        self._consumed_intervals.add(opening.step)
        probabilities = self.state.belief.probabilities
        order = sorted(range(len(probabilities)), key=lambda i: -probabilities[i])
        winner = order[0]
        margin = probabilities[winner] - probabilities[order[1]]
        status = 'unknown' if winner == len(HYPOTHESES) else 'hypothesis'
        if ('no_abstention' not in self.ablations and (probabilities[winner] < self.scm_policy['minimum_probability']
                                                       or margin < self.scm_policy['minimum_margin'])):
            status = 'abstain'
        # Interventional equivalence: hypotheses whose predictions under the
        # dispatched command match the winner's within one residual scale on
        # every channel are not separated by THIS hour's evidence (for example,
        # a heating fault while HVAC is idle). The filter's posterior already
        # accumulates evidence over time, so the class does not override it.
        # It (a) lists mechanisms this hour could not verify and (b) explains
        # an abstention: when the two leading states differ in cause set but
        # are interventionally equivalent now, the status is 'confounded' -
        # an ambiguity a probe exciting the mechanism could resolve.
        equivalence_class, class_causes, unverified = [], [], []
        if winner < len(HYPOTHESES):
            reference = predictions[winner]
            members = [index for index, prediction in enumerate(predictions)
                       if all(abs(getattr(prediction, key) - getattr(reference, key)) <= scales[key]
                              for key in SCALES)]
            equivalence_class = [HYPOTHESES[index].name for index in members]
            class_causes = sorted({HYPOTHESES[index].causes for index in members})
            unverified = sorted({cause for causes in class_causes for cause in causes}
                                - set(HYPOTHESES[winner].causes))
            runner_up = order[1]
            if ('no_confounded' not in self.ablations
                    and status == 'abstain' and runner_up < len(HYPOTHESES) and runner_up in members
                    and HYPOTHESES[runner_up].causes != HYPOTHESES[winner].causes):
                status = 'confounded'
        self.latest = dict(status=status, reason='provisional_response_model',
                           causes=list(HYPOTHESES[winner].causes) if winner < len(HYPOTHESES) else [],
                           probabilities=list(probabilities), minimum_scaled_loss=best,
                           evidence_id=source, source_step=opening.step, available_at=settled.step,
                           calibration_status='not_calibrated_for_final_evaluation',
                           unsupported=['pv_vs_forecast', 'battery_capacity'],
                           equivalence_class=equivalence_class, class_causes=[list(c) for c in class_causes],
                           unverified_mechanisms=unverified)
        if self.response_policy is not None:
            from .home_online import disposition
            states = self.response_policy['states']
            sample = dict(source_step=opening.step, available_at=settled.step, observed=observed,
                          predictions={h.name: {key: getattr(p, key) for key in SCALES}
                                       for h, p in zip(HYPOTHESES, predictions, strict=True) if h.name in states})
            # The placeholder label is required by the offline record schema;
            # prediction never reads it. Evaluator truth is not available here.
            current = disposition(dict(split='development', physical_group='online', label='unknown',
                                       samples=[sample]), self.response_policy)
            selected = next((h for h in HYPOTHESES if h.name == current['predicted']), None)
            self.latest.update(status=current['status'], reason=current['reason'],
                               calibration_status=current['calibration_status'],
                               response_posterior=current['posterior'],
                               causes=list(selected.causes) if selected and current['status'] == 'hypothesis' else [],
                               response_confidence=current['confidence'], response_margin=current['margin'])
        return self.latest

    def _bayes_update(self, opening, settled, predictions, observed):
        """Independent static baseline; never touches the SCM filter state."""
        if self.bayes_policy is None:
            raise ValueError('bayesian_diagnosis needs a fitted Bayesian baseline policy')
        from .bayes_baseline import posterior
        from .home_calibration import CHANNELS
        by_name = {h.name: p for h, p in zip(HYPOTHESES, predictions, strict=True)}
        states = tuple(self.bayes_policy['states'])
        probabilities, status, winner = posterior(
            observed, {state: {c: getattr(by_name[state], c) for c in CHANNELS} for state in states},
            self.bayes_policy)
        self._consumed_intervals.add(opening.step)
        weights = dict(zip(states, probabilities))
        self._bayes_probabilities = tuple(weights.get(h.name, 0.) for h in HYPOTHESES)
        selected = next(h for h in HYPOTHESES if h.name == states[winner])
        self.latest = dict(status=status, reason='static_gaussian_bayes_baseline',
                           causes=list(selected.causes) if status == 'hypothesis' else [],
                           probabilities=list(self._bayes_probabilities), source_step=opening.step,
                           available_at=settled.step, calibration_status='fit_split_gaussian_scales',
                           unsupported=['unmodeled_causes', 'temporal_accumulation'])
        return self.latest

    def ranking_weights(self, *, diagnosis_free=False):
        if diagnosis_free:
            return (1.,) + (0.,) * (len(HYPOTHESES) - 1)
        if self._bayes_probabilities is not None:
            return self._bayes_probabilities
        if self._reference_probabilities is not None:
            return self._reference_probabilities
        if self.bayes_policy is not None:
            from .bayes_baseline import prior
            states = tuple(self.bayes_policy['states'])
            weights = dict(zip(states, prior(states)))
            return tuple(weights.get(h.name, 0.) for h in HYPOTHESES)
        weights = self.state.belief.probabilities[:-1]
        total = sum(weights)
        return tuple(value / total for value in weights) if total else (1.,) + (0.,) * (len(weights) - 1)
