"""Fit and compare matched diagnosis baselines on the declared weather fixture."""

from collections import Counter
import json
from statistics import mean

from hems_sim.diagnosis.baselines import Signature, categorical_likelihood, rule_weights
from hems_sim.diagnosis.joint_filter import EvidenceStamp, JointFilter, JointState, StateSpace
from hems_sim.paths import ROOT


def main():
    directory = ROOT / 'reports/setup'
    weather = json.loads((directory / 'scm_likelihood_pilot.json').read_bytes())
    balanced, = (row for row in weather['sensitivity'] if row['prior_bias'] == .5)
    fit, evaluation = weather['fit_rows'], balanced['observations']
    assert not {row['target'] for row in fit} & {row['target'] for row in evaluation}
    values = ('consistent', 'inconsistent')
    tables = []
    for label in (0, 1):
        counts = Counter(row['issue_consistency']['status'] for row in fit if row['synthetic_label'] == label)
        assert set(counts) <= set(values)
        tables.append({value: (counts[value] + 1) / (sum(counts.values()) + len(values)) for value in values})
    space = StateSpace(weather['graph_id'], (JointState('nominal'), JointState('bias', ('outdoor_forecast_bias',))))
    filter_ = JointFilter(space)
    results = []
    for row in evaluation:
        status = row['issue_consistency']['status']
        step = row['issue']
        assert row['issue_consistency']['available_at'] <= step
        item = Signature('issue_consistency', status, EvidenceStamp(f'fixture-issued:{step}', step))
        rule = rule_weights((item,), {('issue_consistency', v): state.state_id
                                      for v, state in zip(values, space.states, strict=True)},
                            tuple(state.state_id for state in space.states))
        prior = filter_.initialize(step, (.5, .5))
        likelihood = categorical_likelihood(prior, (item,), {'issue_consistency': tables}, version='weather-fixture-v1')
        posterior = filter_.condition(prior, likelihood).posterior.probabilities
        results.append(dict(issue=step, label=row['synthetic_label'], rule_class=int(rule[1]),
                            probability_bias=posterior[1]))
    brier = mean((row['probability_bias'] - row['label']) ** 2 for row in results)
    assert brier < .25 and all(row['rule_class'] == row['label'] for row in results)
    risk_coverage = []
    for threshold in (.5, .75, .9, .95):
        admitted = [row for row in results if round(max(row['probability_bias'], 1 - row['probability_bias']), 12)
                    >= threshold]
        errors = sum((row['probability_bias'] > .5) != row['label'] for row in admitted)
        risk_coverage.append(dict(threshold=threshold, admitted=len(admitted), errors=errors,
                                  coverage=len(admitted) / len(results),
                                  risk=errors / len(admitted) if admitted else None))
    report = dict(status='PASS', scope='declared deterministic forecast generator, one paired calibration group',
                  fit_group=weather['fit_group'], calibration_group=weather['calibration_group'],
                  held_out_used=False, smoothing_pseudocount=1, conditional_tables=tables,
                  brier=brier, prior_only_brier=.25, known_cause_risk_coverage=risk_coverage, results=results)
    (directory / 'diagnosis_baseline_validation.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f'PASS {len(results)} paired labels, Bayesian Brier {brier:.4f}')


if __name__ == '__main__':
    main()
