"""Static Gaussian Bayesian diagnosis baseline (researcher decision 2026-11-30).

Deliberately different from the Dynamic SCM filter in two ways:

* no temporal memory: every hour starts again from the same prior, so evidence
  from earlier hours is never accumulated;
* its own likelihood: an isotropic-per-channel Gaussian whose standard
  deviations are maximum-likelihood (RMS) residuals of the correct hypothesis,
  fit only on fit-split online responses. The SCM uses provisional or max-abs
  envelope scales and an explicit unmodeled-cause state; this baseline has no
  unknown state and can only choose among the known catalogue or abstain.

The prior and the abstention rule (probability and margin) match the SCM so
that the paired comparison isolates memory and likelihood, not thresholds.
"""
from math import exp, isfinite, log, sqrt

from .home_calibration import CHANNELS

SCHEMA = 'home-bayes-baseline-v1'
NUMERICAL_FLOOR = 1e-4
MINIMUM_PROBABILITY = .59
MINIMUM_MARGIN = .1


def fit_gaussian_scales(records, states, *, numerical_floor=NUMERICAL_FLOOR):
    """Per-channel RMS residual of the labelled hypothesis on fit-split records."""
    if not isfinite(numerical_floor) or numerical_floor <= 0:
        raise ValueError('Invalid numerical floor')
    squares = dict.fromkeys(CHANNELS, 0.)
    count = 0
    coverage = {state: set() for state in states}
    for row in records:
        if row['split'] != 'fit':
            raise ValueError('Bayesian baseline parameters can only be fit on fit-split evidence')
        if row['label'] not in states:
            continue  # unmodeled-cause rows carry no correct catalogue prediction
        coverage[row['label']].add(row['physical_group'])
        for sample in row['samples']:
            predicted = sample['predictions'][row['label']]
            for channel in CHANNELS:
                residual = sample['observed'][channel] - predicted[channel]
                if not isfinite(residual):
                    raise ValueError('Non-finite residual in fit evidence')
                squares[channel] += residual ** 2
            count += 1
    if not count or any(not groups for groups in coverage.values()):
        raise ValueError('Missing fit support for a known response hypothesis')
    scales = {channel: max(numerical_floor, sqrt(total / count)) for channel, total in squares.items()}
    return dict(schema=SCHEMA, states=list(states), scales=scales, samples=count,
                fit_groups={state: sorted(groups) for state, groups in coverage.items()},
                prior={'nominal': .9, 'other_total': .1}, minimum_probability=MINIMUM_PROBABILITY,
                minimum_margin=MINIMUM_MARGIN, held_out_used=False)


def validate_policy(policy, states):
    scales = policy.get('scales', {})
    if (policy.get('schema') != SCHEMA or tuple(policy.get('states', ())) != tuple(states)
            or policy.get('held_out_used') is not False or set(scales) != set(CHANNELS)
            or any(type(v) not in (int, float) or not isfinite(v) or v <= 0 for v in scales.values())
            or policy.get('minimum_probability') != MINIMUM_PROBABILITY
            or policy.get('minimum_margin') != MINIMUM_MARGIN):
        raise ValueError('Invalid Bayesian baseline policy')


def prior(states):
    """Same nominal-heavy prior as the SCM, renormalized without an unknown state."""
    if states[0] != 'nominal':
        raise ValueError('The first catalogue state must be nominal')
    return (.9,) + (.1 / (len(states) - 1),) * (len(states) - 1)


def posterior(observed, predictions, policy):
    """Return (probabilities in policy state order, status, winner index)."""
    states = tuple(policy['states'])
    scales = policy['scales']
    log_weights = []
    for state, p in zip(states, prior(states)):
        loss = sum(((observed[c] - predictions[state][c]) / scales[c]) ** 2 for c in CHANNELS) / 2
        log_weights.append(-loss + log(p))
    peak = max(log_weights)
    weights = [exp(value - peak) for value in log_weights]
    total = sum(weights)
    probabilities = [value / total for value in weights]
    order = sorted(range(len(states)), key=lambda i: -probabilities[i])
    margin = probabilities[order[0]] - (probabilities[order[1]] if len(order) > 1 else 0.)
    accepted = probabilities[order[0]] >= policy['minimum_probability'] and margin >= policy['minimum_margin']
    return probabilities, 'hypothesis' if accepted else 'abstain', order[0]
