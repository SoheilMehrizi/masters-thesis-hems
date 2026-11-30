"""Audit public-meter separation and matched diagnostic baselines on saved blocks."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import fsum, log

from hems_sim.paths import ROOT
from hems_sim.diagnosis.home_calibration import predict


def signature(row, states, parameters, radius):
    result = predict(row, states, parameters)
    compatible = tuple(state for state, loss in result['losses'].items() if loss <= radius)
    return '|'.join(compatible) if compatible else 'unknown'


def main():
    evidence_path = ROOT / 'reports/setup/home_response_calibration_validation.json'
    evidence = json.loads(evidence_path.read_text())
    states = tuple(evidence['states'])
    catalogue = (*states, 'unknown')
    parameters = evidence['parameters']
    rows = []
    for name, expected in evidence['record_sha256'].items():
        raw = (ROOT / name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError('Response evidence changed after freezing')
        value = json.loads(raw)
        rows.extend(value if isinstance(value, list) else [value])
    fit = [row for row in rows if row['split'] == 'fit']
    # A fit-only error envelope, not a calibrated population confidence bound.
    radius = max(predict(row, states, parameters)['losses'][row['label']]
                 for row in fit if row['label'] != 'unknown') + 1e-6
    counts = {state: Counter() for state in catalogue}
    for row in fit:
        counts[row['label']][signature(row, states, parameters, radius)] += 1
    vocabulary = sorted({key for counter in counts.values() for key in counter})
    tables = {state: {key: (counts[state][key] + 1) / (sum(counts[state].values()) + len(vocabulary))
                      for key in vocabulary} for state in catalogue}
    comparison = []
    for split in ('calibration', 'development'):
        for row in (row for row in rows if row['split'] == split):
            feature = signature(row, states, parameters, radius)
            rule = feature if feature in catalogue else 'abstain'
            posterior = None
            if feature in vocabulary:
                total = fsum(tables[state][feature] for state in catalogue)
                posterior = {state: tables[state][feature] / total for state in catalogue}
            bayes = max(posterior, key=posterior.get) if posterior else 'abstain'
            comparison.append(dict(split=split, group=row['physical_group'], seed=row['seed'], label=row['label'],
                                   signature=feature, rule=rule, bayes=bayes, posterior=posterior,
                                   brier=fsum((p - (state == row['label'])) ** 2 for state, p in posterior.items())
                                         / len(catalogue) if posterior else None))
    # Battery factorial: identical first-interval predictions from the public
    # opening state; only evaluator labels select paired receipts here.
    pairs = defaultdict(dict)
    for row in rows:
        if row['split'] == 'development' and row['label'] in ('nominal', 'battery-efficiency-loss'):
            pairs[row['physical_group'], row['seed']][row['label']] = row
    factorial = []
    tolerance = parameters['scales']['battery_kwh'] * 2
    for (group, seed), pair in pairs.items():
        healthy, physical = (pair[label]['samples'][0] for label in ('nominal', 'battery-efficiency-loss'))
        assert healthy['source_step'] == physical['source_step']
        assert healthy['predictions'] == physical['predictions'], 'Opening public state is not matched'
        for equipment, sample in ((False, healthy), (True, physical)):
            for model_changed in (False, True):
                reference = sample['predictions']['nominal']['battery_kwh']
                operational = sample['predictions']['battery-efficiency-loss' if model_changed else 'nominal']['battery_kwh']
                measured = sample['observed']['battery_kwh']
                terminal = sample['observed']['battery_terminal_kwh']
                assert terminal == healthy['observed']['battery_terminal_kwh']
                response_changed = abs(measured - reference) > tolerance
                prediction_changed = abs(operational - reference) > tolerance
                assert response_changed == equipment and prediction_changed == model_changed
                factorial.append(dict(group=group, seed=seed, source_step=sample['source_step'],
                                      available_at=sample['available_at'], observed_terminal_kwh=terminal,
                                      observed_energy_kwh=measured, reference_kwh=reference, operational_kwh=operational,
                                      physical_response_changed=response_changed,
                                      operational_prediction_changed=prediction_changed,
                                      interpretation='Model-version difference is not by itself an equipment fault'))
    summaries = {}
    for split in ('calibration', 'development'):
        selected = [row for row in comparison if row['split'] == split]
        summaries[split] = dict(assigned=len(selected), physical_groups=len({row['group'] for row in selected}),
                               rule_correct=sum(row['rule'] == row['label'] for row in selected),
                               rule_abstain=sum(row['rule'] == 'abstain' for row in selected),
                               bayes_correct=sum(row['bayes'] == row['label'] for row in selected),
                               bayes_abstain=sum(row['bayes'] == 'abstain' for row in selected),
                               brier_mean=fsum(row['brier'] for row in selected if row['brier'] is not None)
                                          / sum(row['brier'] is not None for row in selected))
    report = dict(status='PASS', held_out_used=False, evidence_sha256=sha256(evidence_path.read_bytes()).hexdigest(),
                  fit_radius=radius, smoothing_pseudocount=1, prior='balanced_staged_catalogue',
                  scope='matched fixed-action public response blocks; adapted categorical diagnostic baselines',
                  summaries=summaries, comparisons=comparison, battery_factorial=factorial,
                  conditional_limits=['Battery energy is SOC times nominal capacity; capacity loss remains unsupported',
                                      'Operational prediction changes are version evidence, not proof of model error',
                                      'EV shortfall without measured service headroom cannot distinguish cascade from charger fault',
                                      'Unexcited mechanisms remain confounded; missing dimensions are unsupported',
                                      'Noisy or general online trajectories require separate calibration'])
    (ROOT / 'reports/setup/home_identifiability_validation.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print('PASS', len(factorial), 'public-meter factorial cases;', summaries)


if __name__ == '__main__':
    main()
