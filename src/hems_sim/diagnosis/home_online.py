"""Instantaneous response disposition; no serial independence or causal certainty.

Fit residual parameters and select a threshold on separate online trajectories.
An unexcited joint state cannot be selected by a nominal-heavy prior. Temporal
beliefs may guide ranking but do not bypass this public-response disposition.
"""
from math import isfinite

from .home_calibration import CHANNELS, THRESHOLDS, predict, score


def response_record(row, *, split, group, label, states, capacity):
    predictions = row['response_predictions']
    if any(not predictions[state]['supported'] for state in states):
        return None
    settled = row['settled']
    meters = dict(settled['meters'])
    observed = {key: meters[key] for key in CHANNELS if key not in ('temperature_c', 'battery_kwh')}
    observed.update(temperature_c=settled['temperature_c'], battery_kwh=settled['battery_soc'] * capacity)
    return dict(split=split, physical_group=group, label=label,
                samples=[dict(source_step=row['step'], available_at=settled['step'], observed=observed,
                              predictions={state: {key: predictions[state][key] for key in CHANNELS}
                                           for state in states})])


def select_policy(rows, states, parameters):
    if not rows or any(row['split'] != 'calibration' for row in rows):
        raise ValueError('Online selection requires calibration-only responses')
    fit_groups = {group for groups in parameters['fit_groups'].values() for group in groups}
    if fit_groups.intersection(row['physical_group'] for row in rows):
        raise ValueError('Online calibration overlaps fitting evidence')
    grid = []
    for threshold in THRESHOLDS:
        metrics = score(rows, states, parameters, threshold)
        # Never imply all causes are identifiable in passive operation. Each
        # emitted label needs correct support in at least two physical windows.
        emitted = {row['predicted'] for row in metrics['predictions']
                   if row['confidence'] >= threshold and row['margin'] >= .1}
        supported = {state for state, groups in metrics['correct_support'].items() if len(groups) >= 2}
        passed = bool(emitted) and metrics['errors'] == 0 and emitted <= supported
        grid.append(dict(threshold=threshold, passed=passed, **metrics))
    passing = [row for row in grid if row['passed']]
    chosen = max(passing, key=lambda row: (row['grouped_coverage'], row['threshold'])) if passing else None
    return dict(status='candidate_pass' if chosen else 'insufficient_online_support', grid=grid,
                selected_threshold=chosen['threshold'] if chosen else None, margin=.1,
                supported_labels=[state for state, groups in chosen['correct_support'].items()
                                  if len(groups) >= 2] if chosen else [])


def validate_policy(policy, states):
    if (policy.get('schema') != 'home-online-response-v1' or tuple(policy.get('states', ())) != tuple(states)
            or policy.get('status') != 'calibration_pass' or policy.get('held_out_used') is not False
            or policy.get('threshold') not in THRESHOLDS or policy.get('margin') != .1
            or not policy.get('supported_labels')
            or not set(policy['supported_labels']) <= set((*states, 'unknown'))):
        raise ValueError('Invalid online diagnostic policy')
    parameters = policy['parameters']
    if (set(parameters['scales']) != set(CHANNELS) or
            any(type(v) not in (float, int) or not isfinite(v) or v <= 0 for v in parameters['scales'].values())
            or parameters['unknown_log_weight'] != -12.):
        raise ValueError('Invalid online likelihood parameters')


def disposition(record, policy):
    states = tuple(policy['states'])
    validate_policy(policy, states)
    result = predict(record, states, policy['parameters'])
    accepted = (result['confidence'] >= policy['threshold'] and result['margin'] >= policy['margin']
                and result['predicted'] in policy['supported_labels'])
    return result | dict(status=('unknown' if result['predicted'] == 'unknown' else 'hypothesis')
                         if accepted else 'abstain', reason='online_response_calibration',
                         calibration_status='development_online_response_candidate')
