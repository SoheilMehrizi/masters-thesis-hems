"""Approved isolated one-interval probe admission and lexicographic test value."""
from dataclasses import dataclass
from math import fsum, isclose, isfinite

from hems_sim.controllers.home_planning import admit


def admit_probe(opening, baseline, proposal, predictions, contract, nominal, *, policy,
                used_probes, allowed_actions, ev_minimum_kwh, isolated_simulation, cancelled=False):
    if cancelled:
        return 'cancelled'
    if isolated_simulation is not True:
        return 'isolated_simulation_required'
    if (policy['status'] != 'authorized_simulation_only' or policy['duration_intervals'] != 1
            or policy['maximum_devices_per_probe'] != 1):
        return 'unsupported_probe_policy'
    if type(used_probes) is not int or not 0 <= used_probes < policy['maximum_probes_per_episode']:
        return 'probe_budget_exhausted'
    changes = {name: abs(getattr(proposal, name) - getattr(baseline, name)) for name in ('hvac', 'battery', 'ev')}
    changed = [name for name, delta in changes.items() if delta > 1e-12]
    if len(changed) != 1:
        return 'one_device_probe_required'
    name = changed[0]
    if changes[name] > policy['maximum_normalized_command_change'][name] + 1e-12:
        return 'probe_magnitude_exceeded'
    predictions = tuple(predictions)
    if not predictions:
        return 'missing_probe_prediction'
    for prediction in predictions:
        reason = admit(opening, proposal, prediction, contract, nominal, ev_minimum_kwh=ev_minimum_kwh,
                       allowed_actions=allowed_actions)
        if reason:
            return reason
    return ''


@dataclass(frozen=True)
class LexicographicTestValue:
    status: str
    passive: tuple[float, float, float]
    after_test: tuple[float, float, float]
    improvement: tuple[float, float, float]


def evaluate_test(prior, likelihoods, outcomes, *, burden):
    """Use the approved deadline, comfort, cost order without invented weights.

outcomes[decision][hypothesis] is a (kWh shortfall, degree-hours, currency)
vector. Likelihoods describe one joint probe outcome per hypothesis.
"""
    def distribution(row):
        return bool(row) and all(isfinite(v) and 0 <= v <= 1 for v in row) and isclose(fsum(row), 1., abs_tol=1e-12, rel_tol=0)

    if (not distribution(prior) or len(likelihoods) != len(prior)
            or not all(distribution(row) for row in likelihoods)
            or len({len(row) for row in likelihoods}) != 1 or not outcomes
            or len(burden) != 3 or not all(isfinite(v) and v >= 0 for v in burden)
            or any(len(row) != len(prior) for row in outcomes)
            or any(len(vector) != 3 or not all(isfinite(v) for v in vector) or min(vector[:2]) < 0
                   for row in outcomes for vector in row)):
        raise ValueError('Invalid probe probabilities, outcomes or burden units')

    def best(mass):
        return min(tuple(fsum(p * vector[k] for p, vector in zip(mass, row, strict=True)) for k in range(3))
                   for row in outcomes)

    passive = best(prior)
    branches = [best(tuple(p * likelihood for p, likelihood in zip(prior, column, strict=True)))
                for column in zip(*likelihoods, strict=True)]
    after = tuple(fsum(branch[k] for branch in branches) + burden[k] for k in range(3))
    delta = tuple(before - following for before, following in zip(passive, after, strict=True))
    return LexicographicTestValue('positive_value' if after < passive else 'prefer_passive', passive, after, delta)


def _clusters(predictions, scales):
    """Group hypotheses whose predicted meters agree within one residual scale."""
    labels, representatives = [], []
    for prediction in predictions:
        for index, reference in enumerate(representatives):
            if all(abs(getattr(prediction, key) - getattr(reference, key)) <= scales[key] for key in scales):
                labels.append(index)
                break
        else:
            representatives.append(prediction)
            labels.append(len(representatives) - 1)
    return labels, len(representatives)


def _likelihoods(labels, width):
    return tuple(tuple(1. if column == label else 0. for column in range(width)) for label in labels)


def select_probe(*, opening, baseline, belief, hypotheses, decision_outcomes, predict, contract, nominal,
                 policy, used_probes, allowed_actions, ev_minimum_kwh, scales, price):
    """Value-based selection of one approved one-device probe (or passive observation).

    belief/hypotheses: supported hypotheses and their probabilities (sum to 1).
    decision_outcomes[d][h]: (EV shortfall kWh, comfort °C·h, cost) of the next
    decision d if hypothesis h is true (from the Twin, evaluated by the caller).
    predict(action, hypothesis) -> HomePrediction of the coming hour.
    The passive comparator is the information revealed by the baseline command
    itself; a probe must beat it after its own predicted burden and pass
    admit_probe under every supported hypothesis.
    Returns (action or None, record).
    """
    record = dict(status='passive', reason='no_valuable_probe', candidates=[])
    if used_probes >= policy['maximum_probes_per_episode']:
        record['reason'] = 'probe_budget_exhausted'
        return None, record
    if len(hypotheses) < 2:
        record['reason'] = 'single_supported_hypothesis'
        return None, record
    base_predictions = [predict(baseline, h) for h in hypotheses]
    labels, width = _clusters(base_predictions, scales)
    passive = evaluate_test(belief, _likelihoods(labels, width), decision_outcomes, burden=(0., 0., 0.)).after_test
    reference = base_predictions[int(max(range(len(belief)), key=lambda i: belief[i]))]
    best = None
    for name in ('hvac', 'battery', 'ev'):
        if name not in allowed_actions:
            continue
        for sign in (1., -1.) if name != 'ev' else (1.,):
            value = getattr(baseline, name) + sign * policy['maximum_normalized_command_change'][name]
            low, high = (0., 1.) if name == 'ev' else (-1., 1.)
            value = min(high, max(low, value))
            if abs(value - getattr(baseline, name)) < 1e-12 or (name == 'ev' and not opening.ev_connected):
                continue
            proposal = type(baseline)(**{**vars(baseline), name: value})
            predictions = [predict(proposal, h) for h in hypotheses]
            if not all(p.supported for p in predictions):
                continue
            map_prediction = predictions[int(max(range(len(belief)), key=lambda i: belief[i]))]
            burden = (0., max(0., contract.comfort_loss(map_prediction.temperature_c)
                              - contract.comfort_loss(reference.temperature_c)),
                      max(0., map_prediction.grid_kwh - reference.grid_kwh) * price)
            probe_labels, probe_width = _clusters(predictions, scales)
            if probe_width <= width:
                record['candidates'].append(dict(device=name, value=value, status='no_extra_separation'))
                continue
            after = evaluate_test(belief, _likelihoods(probe_labels, probe_width), decision_outcomes,
                                  burden=burden).after_test
            reason = admit_probe(opening, baseline, proposal, predictions, contract, nominal, policy=policy,
                                 used_probes=used_probes, allowed_actions=allowed_actions,
                                 ev_minimum_kwh=ev_minimum_kwh, isolated_simulation=True)
            record['candidates'].append(dict(device=name, value=value, separated_outcomes=probe_width,
                                             after=list(after), admission=reason or 'admitted'))
            if reason or not after < passive:
                continue
            if best is None or after < best[0]:
                best = (after, proposal, name)
    if best is None:
        return None, record
    record.update(status='probe', reason='positive_value_after_burden', device=best[2], passive=list(passive),
                  after=list(best[0]))
    return best[1], record
