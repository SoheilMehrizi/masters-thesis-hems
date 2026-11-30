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
