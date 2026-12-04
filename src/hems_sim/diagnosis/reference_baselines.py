"""Diagnostic baselines reproduced from the project's reference papers (approved 2026-12-04).

Each class is an hourly diagnoser with the same interface: update(...) -> public
disposition dict, and `probabilities` over the shared catalogue HYPOTHESES for Twin
ranking. Every mechanism kept, changed or omitted is listed in
docs/research/REFERENCE_DIAGNOSERS.md.

* DiagnosticBN - Mosteiro-Romero, Wang, Taal et al., "Whole building HVAC diagnostic
  Bayesian networks for comfort-related fault detection and diagnosis", Building and
  Environment 305 (2026) 115265. Binary fault and symptom nodes; a symptom is detected
  when |measured - expected| > threshold (Eq. 2); data-driven thresholds k*sigma of
  fault-free deviations (Eq. 3, k in {0.5, 1, 3}); priors 2 % component, 5 % control,
  2 % sensor; Noisy-OR CPTs ('uniform' 95 % or 'weighted' strong 90 % / weak 30 %),
  leak 0; exact inference (here by enumeration, equal to pgmpy variable elimination);
  a fault is present if its posterior is at least 50 %; hourly mode.
* EECL - Huang, Ghalamsiah, Patharkar et al., "An entropy-based causality framework for
  cross-level faults diagnosis and isolation in building HVAC systems", Energy and
  Buildings 317 (2024) 114378. Algorithm 1: random-forest importance (> 0.05) for all
  faults, pairwise faults and fault vs baseline; ranking by maximum importance; per-day
  normalisation to baseline; Eigen-Entropy of the cosine-similarity magnitude matrix
  (Eqs. 4-6); synchronicity when EE_q / q < epsilon; probability of necessity (Eq. 2)
  >= 0.5, else drop the last-ranked evidence node; BN = faults linked to selected nodes.
* AgenticFDD - Li et al., "Agentic fault detection and diagnosis for building HVAC
  systems using AI agent, ontology, and diagnosis rules". Generalised sequential rules
  per control loop (A sensor, B actuator, C load, D plant in other loops, E setpoint),
  a virtual model driven by measured energy, an ontology of the home's control loops and
  an AI agent that runs the rule tool and reports. Scripted runs pass the tool's result
  through; a live model may interpret it.
"""
from itertools import product
from math import isfinite, log

import numpy as np

CHANNELS = ('temperature_c', 'heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh', 'battery_kwh')
# Fault nodes. Kind decides the prior (paper Table 3 operational case).
FAULTS = {'heating_capacity': 'component', 'cooling_capacity': 'component', 'ev_power': 'component',
          'battery_discharge': 'component', 'battery_efficiency': 'component',
          'thermal_model_mismatch': 'control', 'indoor_temperature_sensor': 'sensor'}
PRIORS = {'component': .02, 'control': .05, 'sensor': .02}
SYMPTOMS = {'temperature_c': 'temperature deviation', 'heating_kwh': 'heating energy deviation',
            'cooling_kwh': 'cooling energy deviation', 'ev_grid_kwh': 'EV charging energy deviation',
            'battery_terminal_kwh': 'battery terminal energy deviation', 'battery_kwh': 'stored energy deviation'}
# Expert structure (paper section 4.2.4, 'Weighted' case 4.3.2): for each symptom the most
# likely component/control faults are strong links, the rest weak; sensor faults strong.
EXPERT_LINKS = {
    ('heating_capacity', 'temperature_c'): 'strong', ('heating_capacity', 'heating_kwh'): 'strong',
    ('cooling_capacity', 'temperature_c'): 'strong', ('cooling_capacity', 'cooling_kwh'): 'strong',
    ('thermal_model_mismatch', 'temperature_c'): 'weak',
    ('indoor_temperature_sensor', 'temperature_c'): 'strong',
    ('ev_power', 'ev_grid_kwh'): 'strong',
    ('battery_discharge', 'battery_terminal_kwh'): 'strong', ('battery_discharge', 'battery_kwh'): 'weak',
    ('battery_efficiency', 'battery_kwh'): 'strong', ('battery_efficiency', 'battery_terminal_kwh'): 'weak',
}
CPT_CASES = {'uniform': {'strong': .95, 'weak': .95}, 'weighted': {'strong': .9, 'weak': .3}}
THRESHOLD_MULTIPLES = (.5, 1., 3.)
NUMERICAL_FLOOR = 1e-4


def residuals(observed, expected):
    return {c: observed[c] - expected[c] for c in CHANNELS}


def fault_free_sigma(residual_rows, *, floor=NUMERICAL_FLOOR):
    """Eq. 3: standard deviation of fault-free deviations, per channel (fit split only)."""
    if not residual_rows:
        raise ValueError('No fault-free residuals')
    return {c: max(floor, float(np.std([abs(r[c]) for r in residual_rows]))) for c in CHANNELS}


class NoisyOrBN:
    """Binary faults -> binary symptoms with Noisy-OR CPTs; exact posterior by enumeration."""

    def __init__(self, faults, priors, links, *, leak=0.):
        self.faults = tuple(faults)
        self.priors = dict(priors)
        self.links = dict(links)  # (fault, symptom) -> P(symptom | only this fault present)
        self.leak = float(leak)
        self.symptoms = tuple(sorted({s for _, s in self.links}))
        if len(self.faults) > 12 or any(not 0 < self.priors[f] < 1 for f in self.faults) \
                or any(not 0 < p <= 1 for p in self.links.values()) or not 0 <= self.leak < 1:
            raise ValueError('Invalid Noisy-OR network')
        self.states = list(product((0, 1), repeat=len(self.faults)))

    def joint(self, evidence):
        """Posterior over joint fault states given binary evidence on (some) symptoms."""
        weights = []
        for state in self.states:
            w = 1.
            for fault, on in zip(self.faults, state):
                w *= self.priors[fault] if on else 1 - self.priors[fault]
            for symptom, present in evidence.items():
                if symptom not in self.symptoms:
                    continue
                off = 1 - self.leak
                for fault, on in zip(self.faults, state):
                    if on and (fault, symptom) in self.links:
                        off *= 1 - self.links[fault, symptom]
                w *= (1 - off) if present else off
            weights.append(w)
        total = sum(weights)
        if total <= 0:  # evidence impossible under the network (e.g. leak 0): no fault explains it
            return None
        return [w / total for w in weights]

    def marginals(self, joint):
        return {f: sum(p for state, p in zip(self.states, joint) if state[i]) for i, f in enumerate(self.faults)}


def catalogue_weights(bn, joint, hypotheses):
    """Probability of each catalogue hypothesis = posterior of exactly its fault set
    (faults outside the catalogue absent), renormalised over the catalogue."""
    index = {f: i for i, f in enumerate(bn.faults)}
    weights = []
    for h in hypotheses:
        causes = set(h.causes)
        if not causes <= set(bn.faults):
            weights.append(0.)
            continue
        weights.append(sum(p for state, p in zip(bn.states, joint)
                           if {f for f in bn.faults if state[index[f]]} == causes))
    total = sum(weights)
    return tuple(w / total for w in weights) if total > 0 else (1.,) + (0.,) * (len(hypotheses) - 1)


def disposition(present, hypotheses, source):
    """Public status from the set of faults present: catalogue set -> hypothesis, else unknown."""
    names = {tuple(sorted(h.causes)): h for h in hypotheses}
    key = tuple(sorted(present))
    if key in names:
        return dict(status='hypothesis', causes=list(key), reason=source)
    return dict(status='unknown', causes=list(key), reason=source)


class DiagnosticBN:
    """Mosteiro-Romero et al. (2026) DBN on the home's public meters."""
    source = 'mosteiro_romero_2026_dbn'

    def __init__(self, policy, hypotheses):
        self.policy = policy
        self.hypotheses = hypotheses
        strength = CPT_CASES[policy['cpt_case']]
        kinds = policy.get('links') or EXPERT_LINKS  # (fault, symptom) -> 'strong' | 'weak'
        links = {key: strength[kind] for key, kind in kinds.items()}
        faults = tuple(policy.get('faults') or FAULTS)
        self.bn = NoisyOrBN(faults, {f: PRIORS[FAULTS[f]] for f in faults}, links, leak=policy.get('leak', 0.))
        self.thresholds = {c: policy['threshold_multiple'] * policy['sigma'][c] for c in CHANNELS}
        self.probabilities = (1.,) + (0.,) * (len(hypotheses) - 1)

    def symptoms(self, observed, expected):
        r = residuals(observed, expected)
        return {c: abs(r[c]) > self.thresholds[c] for c in self.bn.symptoms}

    def update(self, observed, expected, **_):
        evidence = self.symptoms(observed, expected)
        joint = self.bn.joint(evidence)
        if joint is None:
            # Symptoms no modelled fault can produce (leak 0): the network has no explanation.
            self.probabilities = (1.,) + (0.,) * (len(self.hypotheses) - 1)
            return dict(status='unknown', causes=[], reason=self.source + ':unexplained', symptoms=evidence,
                        probabilities=list(self.probabilities))
        marginals = self.bn.marginals(joint)
        present = {f for f, p in marginals.items() if p >= .5}  # paper: present if posterior >= 50 %
        self.probabilities = catalogue_weights(self.bn, joint, self.hypotheses)
        return dict(disposition(present, self.hypotheses, self.source), symptoms=evidence,
                    fault_posteriors=marginals, probabilities=list(self.probabilities))


# ---------------------------------------------------------------- EECL (Huang et al. 2024)

def eigen_entropy(matrix):
    """Eq. 4: entropy of the normalised eigenvalues of a correlation-magnitude matrix."""
    m = matrix.shape[0]
    values = np.clip(np.linalg.eigvalsh(matrix), 0., None)
    p = values / m
    return float(-sum(x * log(x) for x in p if x > 1e-12))


def cosine_magnitude(series):
    """Eqs. 5-6: |cosine similarity| between every pair of evidence time series (rows)."""
    norms = np.linalg.norm(series, axis=1)
    norms[norms == 0] = 1.
    unit = series / norms[:, None]
    matrix = np.abs(unit @ unit.T)
    np.fill_diagonal(matrix, 1.)
    return matrix


def synchronicity_flags(day, epsilon):
    """Y_q = 1 if NEE_q = EE_q / q < epsilon, q = 2..t, using the first q samples (Algorithm 1, 11-13).

    day: array (t samples x m evidence nodes), already normalised to its baseline."""
    flags = []
    for q in range(2, day.shape[0] + 1):
        ee = eigen_entropy(cosine_magnitude(day[:q].T))
        flags.append(ee / q < epsilon)
    return flags


def probability_of_necessity(n11, n10, n01, n00):
    """Eq. 2 (Tian and Pearl): PN = [P(y) - P(y|x')] / P(x, y).

    n11: fault and synchronous, n10: fault and asynchronous, n01: fault-free and
    synchronous, n00: fault-free and asynchronous."""
    n = n11 + n10 + n01 + n00
    if n11 == 0 or n01 + n00 == 0:
        return 0.
    return ((n11 + n01) / n - n01 / (n01 + n00)) / (n11 / n)


def normalise_to_baseline(fault_day, baseline_day):
    mean = baseline_day.mean(axis=0)
    std = baseline_day.std(axis=0)
    std[std < NUMERICAL_FLOOR] = NUMERICAL_FLOOR
    return (fault_day - mean) / std, (baseline_day - mean) / std


def importance(features, labels, *, seed=0):
    from sklearn.ensemble import RandomForestClassifier
    model = RandomForestClassifier(n_estimators=200, random_state=seed)
    model.fit(features, labels)
    return dict(zip(CHANNELS, model.feature_importances_))


def rank_evidence(datasets, baseline, *, cutoff=.05):
    """Algorithm 1, lines 1-7. datasets: fault -> array (samples x channels)."""
    faults = sorted(datasets)
    stack = np.vstack([datasets[f] for f in faults])
    labels = np.concatenate([[f] * len(datasets[f]) for f in faults])
    every = importance(stack, labels)
    ranked = {}
    for i in faults:
        scores = dict(every)
        for j in faults:
            if j == i:
                continue
            pair = importance(np.vstack([datasets[i], datasets[j]]),
                              np.array([i] * len(datasets[i]) + [j] * len(datasets[j])))
            scores = {c: max(scores[c], pair[c]) for c in CHANNELS}
        versus = importance(np.vstack([datasets[i], baseline]),
                            np.array([i] * len(datasets[i]) + ['baseline'] * len(baseline)))
        scores = {c: max(scores[c], versus[c]) for c in CHANNELS}
        # E'_i: nodes over the importance cutoff in any of the comparisons (their max score)
        chosen = [c for c in CHANNELS if scores[c] > cutoff]
        ranked[i] = sorted(chosen, key=lambda c: -scores[c])
    return ranked


def select_evidence(ranked, days, epsilon):
    """Algorithm 1, lines 8-17. days: fault -> list of (fault_day, baseline_day) arrays."""
    selected, pn_trace = {}, {}
    for fault, nodes in ranked.items():
        nodes = list(nodes)
        trace = []
        while nodes:
            columns = [CHANNELS.index(c) for c in nodes]
            n11 = n10 = n01 = n00 = 0
            for fault_day, baseline_day in days[fault]:
                f, b = normalise_to_baseline(fault_day[:, columns], baseline_day[:, columns])
                for flag in synchronicity_flags(f, epsilon):
                    n11, n10 = n11 + flag, n10 + (not flag)
                for flag in synchronicity_flags(b, epsilon):
                    n01, n00 = n01 + flag, n00 + (not flag)
            pn = probability_of_necessity(n11, n10, n01, n00)
            trace.append(dict(nodes=list(nodes), pn=pn, counts=[n11, n10, n01, n00]))
            if pn >= .5:
                break
            if len(nodes) == 1:
                break  # no causal set found; the top-ranked node is kept (recorded in the trace)
            nodes.pop()  # remove the last-ranked evidence node
        selected[fault] = nodes
        pn_trace[fault] = trace
    return selected, pn_trace


class EECL(DiagnosticBN):
    """BN whose structure was learned by EECL; CPTs and inference as the DBN (paper section
    4.3.4 uses predefined prior and conditional probabilities)."""
    source = 'huang_2024_eecl'

    def __init__(self, policy, hypotheses):
        # Every learned fault -> evidence arc gets the same predefined link strength.
        links = {(f, s): 'strong' for f, nodes in policy['structure'].items() for s in nodes}
        super().__init__(dict(policy, links=links, faults=tuple(policy['structure'])), hypotheses)


# ---------------------------------------------------------------- Agentic FDD (Li et al.)

ONTOLOGY_PATH = 'configs/simulation/home_ontology_v1.json'


def afdd_rules(*, contract, action, observed, expected, virtual_temperature_c, thresholds):
    """Generalised diagnosis rules (paper section 2.3) per control loop of the home.

    Returns a list of findings: dict(loop, fault_class, cause, evidence)."""
    findings = []
    # Indoor temperature loop: objective = comfort band (setpoint range).
    temperature = observed['temperature_c']
    if contract.comfort_loss(temperature) > 1e-9:
        if virtual_temperature_c is not None and abs(temperature - virtual_temperature_c) > thresholds['temperature_c']:
            findings.append(dict(loop='indoor_temperature', fault_class='A_sensor', cause='indoor_temperature_sensor',
                                 evidence=dict(measured=temperature, virtual=virtual_temperature_c)))
        else:
            device = 'heating_kwh' if action.hvac > 0 else 'cooling_kwh' if action.hvac < 0 else None
            if device and expected[device] - observed[device] > thresholds[device]:
                findings.append(dict(loop='indoor_temperature', fault_class='B_actuator',
                                     cause='heating_capacity' if device == 'heating_kwh' else 'cooling_capacity',
                                     evidence=dict(expected=expected[device], measured=observed[device])))
            elif abs(action.hvac) >= .95:
                findings.append(dict(loop='indoor_temperature', fault_class='C_load', cause='thermal_model_mismatch',
                                     evidence=dict(command=action.hvac)))
            else:
                findings.append(dict(loop='indoor_temperature', fault_class='E_setpoint', cause='setpoint',
                                     evidence=dict(command=action.hvac)))
    # D: plant output in the other loops (EV charger, stationary battery).
    if action.ev > 0 and expected['ev_grid_kwh'] - observed['ev_grid_kwh'] > thresholds['ev_grid_kwh']:
        findings.append(dict(loop='ev_charging', fault_class='B_actuator', cause='ev_power',
                             evidence=dict(expected=expected['ev_grid_kwh'], measured=observed['ev_grid_kwh'])))
    if action.battery < 0 and abs(expected['battery_terminal_kwh']) - abs(observed['battery_terminal_kwh']) \
            > thresholds['battery_terminal_kwh']:
        findings.append(dict(loop='battery', fault_class='B_actuator', cause='battery_discharge',
                             evidence=dict(expected=expected['battery_terminal_kwh'],
                                           measured=observed['battery_terminal_kwh'])))
    elif action.battery != 0 and abs(observed['battery_kwh'] - expected['battery_kwh']) > thresholds['battery_kwh']:
        findings.append(dict(loop='battery', fault_class='D_plant', cause='battery_efficiency',
                             evidence=dict(expected=expected['battery_kwh'], measured=observed['battery_kwh'])))
    return findings


class AgenticFDD:
    source = 'li_agentic_fdd'

    def __init__(self, policy, hypotheses, *, agent=None):
        self.policy = policy
        self.hypotheses = hypotheses
        self.thresholds = {c: policy['threshold_multiple'] * policy['sigma'][c] for c in CHANNELS}
        self.agent = agent  # optional live model: callable(findings, ontology) -> list of causes or None
        self.probabilities = (1.,) + (0.,) * (len(hypotheses) - 1)

    def update(self, observed, expected, *, contract, action, virtual_temperature_c, **_):
        findings = afdd_rules(contract=contract, action=action, observed=observed, expected=expected,
                              virtual_temperature_c=virtual_temperature_c, thresholds=self.thresholds)
        causes = {f['cause'] for f in findings}
        interpreted_by = 'rule_tool'
        if self.agent is not None:
            reply = self.agent(findings)
            if reply is not None:
                causes, interpreted_by = set(reply), 'agent'
        known = causes & {c for h in self.hypotheses for c in h.causes}
        result = disposition(causes, self.hypotheses, self.source)
        if result['status'] == 'hypothesis':
            weights = tuple(float(tuple(sorted(h.causes)) == tuple(sorted(causes))) for h in self.hypotheses)
        else:
            # Unknown or out-of-catalogue set: share the belief over catalogue sets inside it.
            inside = [float(bool(h.causes) and set(h.causes) <= known) for h in self.hypotheses]
            weights = tuple(inside) if sum(inside) else (1.,) + (0.,) * (len(self.hypotheses) - 1)
        total = sum(weights)
        self.probabilities = tuple(w / total for w in weights)
        return dict(result, findings=findings, interpreted_by=interpreted_by, probabilities=list(self.probabilities))


def validate_sigma(sigma):
    if set(sigma) != set(CHANNELS) or any(type(v) not in (int, float) or not isfinite(v) or v <= 0
                                         for v in sigma.values()):
        raise ValueError('Invalid fault-free sigma')


AFDD_CAUSES = ('heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge', 'battery_efficiency',
               'thermal_model_mismatch', 'indoor_temperature_sensor', 'setpoint')


def make_afdd_agent(provider):
    """AI agent of Li et al. (live mode): receives the ontology, the tool explanation (expert
    instructions) and the rule tool's findings, and reports the fault set. Any invalid or
    unavailable reply returns None, so the rule tool's own result stands."""
    import json
    from hems_sim.paths import ROOT
    ontology = json.loads((ROOT / ONTOLOGY_PATH).read_text())
    prompt = ('Role: building fault detection and diagnosis agent. You orchestrate a rule-based FDD tool over the '
              'home ontology. The tool applies generalised diagnosis rules per control loop in this order: '
              'A sensor, B actuator, C load, D plant in other loops, E setpoint. Report the faults present this hour '
              'as JSON with exactly one key "causes": a list drawn only from the allowed causes. Use [] for a '
              'healthy hour. Base the answer only on the tool findings and the ontology.')

    def agent(findings):
        body = json.dumps(dict(ontology=ontology, tool_findings=findings, allowed_causes=list(AFDD_CAUSES)),
                          allow_nan=False)
        try:
            reply = provider(prompt, body)
            content = reply.content.strip()
            if content.startswith('```'):
                content = content.strip('`').split('\n', 1)[-1]
            output = json.loads(content)
            causes = output['causes']
            if set(output) != {'causes'} or not isinstance(causes, list) or not set(causes) <= set(AFDD_CAUSES):
                return None
            return causes
        except Exception:  # provider failure or invalid reply: keep the tool's result
            return None
    return agent
