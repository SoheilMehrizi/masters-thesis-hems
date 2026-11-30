"""Auditable whole-episode response calibration, separate from runtime activation.

One physical window is the grouping unit. Parameters are fit on fit episodes;
policy selection uses calibration only. Unknown likelihood is an explicit
development alternative, not a claim of calibrated population novelty risk.
"""
from math import exp, fsum, isfinite, log

CHANNELS = ('temperature_c', 'heating_kwh', 'cooling_kwh', 'ev_grid_kwh',
            'battery_terminal_kwh', 'battery_kwh')
THRESHOLDS = (.5, .55, .59, .65, .75)


def validate_record(row, states):
    if row['split'] not in ('fit', 'calibration', 'development'):
        raise ValueError('Held-out evidence is prohibited')
    if row['label'] not in (*states, 'unknown') or not row['physical_group']:
        raise ValueError('Unknown label or missing physical group')
    if not row['samples']:
        raise ValueError('No jointly supported response samples')
    previous = -1
    for sample in row['samples']:
        if (type(sample['source_step']) is not int or sample['source_step'] <= previous
                or sample['available_at'] != sample['source_step'] + 1
                or set(sample['predictions']) != set(states)):
            raise ValueError('Invalid response chronology or hypothesis coverage')
        previous = sample['source_step']
        for values in (sample['observed'], *sample['predictions'].values()):
            if set(values) != set(CHANNELS) or not all(type(v) in (float, int) and isfinite(v)
                                                     for v in values.values()):
                raise ValueError('Expected finite complete response vectors')


def fit_scales(rows, states, *, numerical_floor=1e-4):
    """Fit conservative residual scales only on correctly labeled fit responses."""
    if not isfinite(numerical_floor) or numerical_floor <= 0:
        raise ValueError('Invalid numerical floor')
    scales = dict.fromkeys(CHANNELS, numerical_floor)
    coverage = {state: set() for state in states}
    for row in rows:
        validate_record(row, states)
        if row['split'] != 'fit':
            raise ValueError('Parameter fitting can only consume fit evidence')
        state = row['label']
        if state == 'unknown':
            continue
        coverage[state].add(row['physical_group'])
        for sample in row['samples']:
            for channel in CHANNELS:
                scales[channel] = max(scales[channel], abs(sample['observed'][channel]
                                                          - sample['predictions'][state][channel]))
    if any(not groups for groups in coverage.values()):
        raise ValueError('Missing fit support for a known response hypothesis')
    return dict(scales=scales, fit_groups={state: sorted(groups) for state, groups in coverage.items()},
                numerical_floor=numerical_floor, unknown_log_weight=-12., prior='balanced_staged_catalogue')


def predict(row, states, parameters):
    """Score a joint episode block; never multiply its serial samples as iid."""
    validate_record(row, states)
    losses = {state: fsum(fsum(((sample['predictions'][state][channel] - sample['observed'][channel])
                                 / parameters['scales'][channel]) ** 2 for channel in CHANNELS)
                              for sample in row['samples']) / (2 * len(row['samples'])) for state in states}
    logs = {state: -loss for state, loss in losses.items()} | {'unknown': parameters['unknown_log_weight']}
    peak = max(logs.values())
    weights = {state: exp(value - peak) for state, value in logs.items()}
    total = fsum(weights.values())
    posterior = {state: weight / total for state, weight in weights.items()}
    order = sorted(posterior, key=lambda key: -posterior[key])
    return dict(predicted=order[0], confidence=posterior[order[0]],
                margin=posterior[order[0]] - posterior[order[1]], posterior=posterior,
                losses=losses, label=row['label'], physical_group=row['physical_group'])


def score(rows, states, parameters, threshold, *, margin=.1):
    predictions = [predict(row, states, parameters) for row in rows]
    groups = sorted({row['physical_group'] for row in rows})
    accepted = [row for row in predictions if row['confidence'] >= threshold and row['margin'] >= margin]
    support = {state: sorted({row['physical_group'] for row in accepted
                             if row['label'] == row['predicted'] == state}) for state in (*states, 'unknown')}
    # Average within each physical group first, including every assigned sample.
    masses = []
    for group in groups:
        all_rows = [row for row in predictions if row['physical_group'] == group]
        chosen = [row for row in accepted if row['physical_group'] == group]
        masses.append((len(chosen) / len(all_rows),
                       sum(row['predicted'] != row['label'] for row in chosen) / len(all_rows)))
    selected_mass = fsum(row[0] for row in masses)
    def grouped_mean(function):
        return fsum(fsum(function(row) for row in predictions if row['physical_group'] == group)
                    / sum(row['physical_group'] == group for row in predictions) for group in groups) / len(groups) if groups else None

    brier = grouped_mean(lambda row: fsum((probability - (state == row['label'])) ** 2
                                          for state, probability in row['posterior'].items()) / len(row['posterior']))
    log_loss = grouped_mean(lambda row: -log(max(1e-300, row['posterior'][row['label']])))
    return dict(episodes=len(rows), physical_groups=len(groups), accepted=len(accepted),
                errors=sum(row['predicted'] != row['label'] for row in accepted),
                grouped_coverage=selected_mass / len(groups) if groups else None,
                grouped_risk=fsum(row[1] for row in masses) / selected_mass if selected_mass else None,
                grouped_brier=brier, prior_only_brier=(1 - 1 / (len(states) + 1)) / (len(states) + 1),
                grouped_log_loss=log_loss, log_probability_floor=1e-300,
                correct_support=support, predictions=predictions)


def calibrate(rows, states, parameters, *, minimum_groups=2, maximum_risk=0.):
    """Use the existing development error/support rule; report failure explicitly."""
    if not rows or any(row['split'] != 'calibration' for row in rows):
        raise ValueError('Policy selection requires calibration-only evidence')
    fit_groups = {group for groups in parameters['fit_groups'].values() for group in groups}
    if fit_groups.intersection(row['physical_group'] for row in rows):
        raise ValueError('Calibration physical groups overlap parameter-fitting groups')
    if type(minimum_groups) is not int or minimum_groups < 1 or not 0 <= maximum_risk < 1:
        raise ValueError('Invalid support or risk requirement')
    grid = []
    for threshold in THRESHOLDS:
        metrics = score(rows, states, parameters, threshold)
        passed = (metrics['grouped_risk'] is not None and metrics['grouped_risk'] <= maximum_risk
                  and all(len(groups) >= minimum_groups for groups in metrics['correct_support'].values()))
        grid.append(dict(threshold=threshold, passed=passed, **metrics))
    passing = [row for row in grid if row['passed']]
    selected = max(passing, key=lambda row: (row['grouped_coverage'], row['threshold'])) if passing else None
    return dict(status='candidate_pass' if selected else 'insufficient_calibration_support',
                selected_threshold=selected['threshold'] if selected else None,
                minimum_groups=minimum_groups, maximum_risk=maximum_risk, margin=.1, grid=grid)
