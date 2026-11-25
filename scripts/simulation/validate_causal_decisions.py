"""Validate bounded diagnostic and intervention predictions on development windows."""

from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from statistics import mean

from hems_sim.controllers.rule_based import CHARGER
from hems_sim.diagnosis.dependent_inference import (
    ContextModel, DependentInference, EvidenceItem, JointEvidence, JointParameters,
)
from hems_sim.diagnosis.disposition import CalibrationRow, DecisionPolicy, diagnose, select_probability_floor
from hems_sim.diagnosis.joint_filter import EvidenceStamp, JointState, StateSpace
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT
from validate_isolated_probe import branch
from validate_mpc import MODEL


LABELS = ('healthy', 'diagnosed', 'unknown')
CAUSE = 'ev_power_derating'
OUTCOMES = ('low', 'intermediate', 'nominal', 'out_of_support')
THRESHOLDS = (.5, .55, .59, .65, .75)
CONTEXT = 'isolated_ev_matched_public_meter'
VERSION = 'matched-ev-development-v1'


def signature(ratio):
    if .4 <= ratio <= .6:
        return 'low'
    if .65 <= ratio <= .85:
        return 'intermediate'
    if .9 <= ratio <= 1.1:
        return 'nominal'
    return 'out_of_support'


def collect(manifest):
    roster = split_roster(manifest)
    groups = {}
    for role, attenuation in (('fit', .8), ('calibration', .75), ('development', .7)):
        group, = [item for item in manifest['groups'] if item['split'] == role]
        start = group['start']
        samples = []
        for seed in manifest['seeds']:
            assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
            for step in range(start, start + 19):
                split_access(roster, role, assignment, step)
            args = dict(start=start, seed=seed, authority=frozenset({CHARGER}))
            passive = branch(candidate=False, **args)
            for label, scale in zip(LABELS, (1, .5, attenuation), strict=True):
                active = branch(candidate=True, derated=label == 'diagnosed',
                                acknowledgement_scale=scale if label == 'unknown' else 1, **args)
                assert active['opening'] == passive['opening']
                commanded = active['command'] * MODEL.ev_kw
                measured = active['settled_meter_kwh'] - passive['settled_meter_kwh']
                samples.append(dict(group_id=group['id'], seed=seed, step=start + 18, label=label,
                                    commanded_kwh=commanded, measured_effect_kwh=measured,
                                    signature=signature(measured / commanded)))
        groups[role] = samples
    return groups


def main():
    configs = ROOT / 'configs/simulation'
    manifest = json.loads((configs / 'benchmark_split_candidate_v1.json').read_bytes())
    groups = collect(manifest)
    graph = sha256((configs / 'causal_graph_structure_v1.json').read_bytes()).hexdigest()
    space = StateSpace(graph, (JointState('nominal'), JointState('charger', (CAUSE,)),
                               JointState('other', unmodeled=True)))
    tables = []
    for label in LABELS:
        counts = Counter(row['signature'] for row in groups['fit'] if row['label'] == label)
        tables.append({key: (counts[key] + 1) / (sum(counts.values()) + len(OUTCOMES)) for key in OUTCOMES})
    likelihood_version = VERSION + ':' + sha256(json.dumps(tables, sort_keys=True).encode()).hexdigest()
    context = ContextModel(CONTEXT, tuple(((i, 1),) for i in range(3)), (likelihood_version,))
    inference = DependentInference(JointParameters(VERSION, space, (1 / 3,) * 3, (context,)))
    scored = []
    posterior_rows = []
    provisional = DecisionPolicy(VERSION, inference.parameter_id, frozenset({CONTEXT}), .5, .1)
    evaluated = []
    for index, row in enumerate(groups['calibration'] + groups['development']):
        case = sha256(f"meter-case-v1:{row['group_id']}:{row['seed']}:{index}".encode()).hexdigest()
        step = row['step']
        state = inference.initialize(episode_id=case, start_step=step, context_id=CONTEXT)
        item = EvidenceItem(case, EvidenceStamp(f'{case}:paired-meter', step), (f'{case}:pair',))
        block = JointEvidence(case, inference.parameter_id, CONTEXT, step, likelihood_version, (item,),
                              tuple(table[row['signature']] for table in tables))
        result = inference.condition(state, block)
        evaluated.append(result)
        verdict = diagnose(inference, result, provisional)
        scored.append(CalibrationRow(row['group_id'], row['label'], verdict.status,
                                     verdict.probability or 0.0, verdict.status == row['label']))
        posterior_rows.append(dict(row, posterior=result.state.belief.probabilities))
        assert diagnose(inference, inference.condition(state), provisional).status == 'abstain'
    chosen = select_probability_floor(scored, THRESHOLDS, maximum_risk=0, minimum_groups=2)
    assert chosen is not None
    assert all(row.correct and row.confidence >= chosen for row in scored)
    frozen = DecisionPolicy(VERSION, inference.parameter_id, frozenset({CONTEXT}), chosen, .1)
    assert [diagnose(inference, result, frozen).status for result in evaluated] == [row.expected for row in scored]
    step = posterior_rows[0]['step']
    state = inference.initialize(episode_id='ambiguous-meter-fixture', start_step=step, context_id=CONTEXT)
    item = EvidenceItem(state.episode_id, EvidenceStamp('ambiguous-meter', step), ('pair',))
    block = JointEvidence(state.episode_id, inference.parameter_id, CONTEXT, step, likelihood_version, (item,),
                          tuple(table['out_of_support'] for table in tables))
    assert diagnose(inference, inference.condition(state, block), frozen).reason == 'ambiguous_assignment'

    # Fit physical response ratios on winter. Calibrate the absolute error
    # envelope in spring and check it on summer without refitting.
    known = LABELS[:2]
    ratios = {label: mean(row['measured_effect_kwh'] / row['commanded_kwh'] for row in groups['fit']
                          if row['label'] == label) for label in known}

    def errors(role):
        return [abs(row['commanded_kwh'] * ratios[row['label']] - row['measured_effect_kwh'])
                for row in groups[role] if row['label'] in ratios]

    radius = max(1e-6, *errors('calibration'))
    validation_errors = errors('development')
    assert all(error <= radius for error in validation_errors)
    brier = mean(sum((value - (label == row['label'])) ** 2
                     for label, value in zip(LABELS, row['posterior'], strict=True)) / len(LABELS)
                 for row in posterior_rows)
    assert brier < 2 / 9
    report = dict(status='PASS', scope='matched isolated EV meter signatures and one-step effects',
                  held_out_used=False, parameter_id=inference.parameter_id, likelihood_version=likelihood_version,
                  groups=groups, tables=tables,
                  threshold=chosen, minimum_margin=.1, risk_budget=0, minimum_groups_per_class=2,
                  grouped_empirical_coverage=1, grouped_empirical_risk=0,
                  diagnosis_rows=[asdict(row) for row in scored], posterior_rows=posterior_rows,
                  brier=brier, prior_only_brier=2 / 9, fitted_effect_ratios=ratios,
                  calibrated_error_radius_kwh=radius, summer_errors_kwh=validation_errors,
                  ambiguity_check='abstain', missing_evidence_check='abstain')
    (ROOT / 'reports/setup/causal_decision_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS grouped floor {chosen:g}, Brier {brier:.4f}, summer effect checks {len(validation_errors)}')


if __name__ == '__main__':
    main()
