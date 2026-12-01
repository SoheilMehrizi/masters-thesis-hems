"""Numerical one-step joint scheduling and independent admission of candidates.

LSTM-derived finite HVAC modes are decision coefficients in a one-hot MILP.
This is explicitly receding one-step control, not a validated long-horizon
thermal guarantee. Every measured violation stays in the outcome trace.
"""
from dataclasses import dataclass
from itertools import product
from math import isfinite

NOISE = 1e-12  # floating-point tie tolerance in ranking
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, brentq, milp

from hems_sim.twins.home import HomeAction, HomeHypothesis


@dataclass(frozen=True)
class HomeCandidate:
    candidate_id: str
    action: HomeAction
    prediction: object
    objective: float


def thermal_actions(twin, opening, contract, hypothesis):
    nominal = twin.nominal
    cache = {}

    def predict(action):
        if action not in cache:
            cache[action] = twin.thermal.predict(opening,
                max(action, 0) * nominal['hvac_heating']['nominal_power'],
                max(-action, 0) * nominal['hvac_cooling']['nominal_power'],
                heating_scale=hypothesis.heating_scale, cooling_scale=hypothesis.cooling_scale,
                offset_c=hypothesis.thermal_offset_c)
        return cache[action]

    grid = (-1., -.5, -.25, -.1, 0., .1, .25, .5, 1.)
    for action in grid:
        if predict(action) is None:
            return {}
    targets = (contract.comfort_low_c + .01, (contract.comfort_low_c + contract.comfort_high_c) / 2,
               contract.comfort_high_c - .01)
    for left, right in zip(grid, grid[1:]):
        for target in targets:
            if (predict(left) - target) * (predict(right) - target) < 0:
                root = brentq(lambda action: predict(action) - target, left, right, xtol=1e-6)
                predict(root)
    # Root-finder intermediate evaluations are not extra executable candidates.
    return {action: value for action, value in cache.items()
            if action in grid or any(abs(value - target) < 1e-4 for target in targets)}


def admit_physical(opening, action, prediction, contract, nominal, *, allowed_actions):
    """Equipment and authority checks also required for every fallback."""
    if not prediction.supported:
        return 'unsupported_prediction'
    if not all(isfinite(value) for value in vars(prediction).values()):
        return 'nonfinite_prediction'
    for name, value in zip(('hvac', 'battery', 'ev'), (action.hvac, action.battery, action.ev)):
        if value and name not in allowed_actions:
            return 'authority_denied'
    if not opening.ev_connected and action.ev:
        return 'ev_disconnected'
    capacity = nominal['stationary_battery']['capacity']
    if not contract.battery_min_soc * capacity - 1e-5 <= prediction.battery_kwh <= contract.battery_max_soc * capacity + 1e-5:
        return 'predicted_battery_violation'
    if opening.ev_connected and not -1e-5 <= prediction.ev_kwh <= nominal['ev_battery']['capacity'] + 1e-5:
        return 'predicted_ev_capacity_violation'
    if contract.import_limit_kw is not None and prediction.grid_kwh > contract.import_limit_kw + 1e-5:
        return 'predicted_import_violation'
    return ''


def admit(opening, action, prediction, contract, nominal, *, ev_minimum_kwh, allowed_actions):
    """Independent deterministic guard; no solver success flag is trusted."""
    reason = admit_physical(opening, action, prediction, contract, nominal, allowed_actions=allowed_actions)
    if reason:
        return reason
    if contract.comfort_loss(prediction.temperature_c) > 1e-5:
        return 'predicted_comfort_violation'
    if opening.ev_connected and prediction.ev_kwh < ev_minimum_kwh - 1e-5:
        return 'predicted_ev_service_violation'
    return ''


def price_aware_allocation(remaining_kwh, hour_capacity_kwh, prices):
    """Greedy cheapest-hours allocation of a linear charging requirement.

    Exact for a single linear store with per-hour capacity and known prices:
    fill the cheapest hours first (earlier hour first on equal price, which is
    the safer choice). Returns the energy to deliver in each hour.
    """
    if remaining_kwh <= 0 or not prices:
        return [0.] * len(prices)
    allocation = [0.] * len(prices)
    left = remaining_kwh
    for index in sorted(range(len(prices)), key=lambda i: (prices[i], i)):
        allocation[index] = min(hour_capacity_kwh, left)
        left -= allocation[index]
        if left <= 1e-12:
            break
    if left > 1e-9:  # not enough capacity: everything that is left is needed now
        allocation[0] += left
    return allocation


def battery_shadow_price(nominal, future_prices):
    """Value of one stored kWh: the highest declared price ahead times nominal efficiency."""
    if not future_prices:
        return 0.
    curve = np.asarray(nominal['stationary_battery']['power_efficiency_curve'], dtype=float)
    efficiency = float(np.mean(curve[:, 1] if curve.shape[1] == 2 else curve[1]))
    return max(future_prices) * efficiency


def schedule_candidates(twin, opening, contract, *, local_step, hypothesis, pv_kwh, load_kwh,
                        import_price, export_price=0., allowed_actions=frozenset({'hvac', 'battery', 'ev'}),
                        hour_prices=None):
    """hour_prices: optional declared prices for local_step, local_step+1, ... (tariff look-ahead).

    Without it the original one-step equal-progress EV rule and zero battery
    value are used, reproducing earlier receipts.
    """
    nominal = twin.nominal
    ev_energy = opening.ev_soc * nominal['ev_battery']['capacity']
    due = next((step for step in contract.ev_deadlines if step > local_step), None)
    target = contract.ev_target_soc * nominal['ev_battery']['capacity']
    rating = nominal['ev_charger']['max_charging_power']
    scaled_conversion = rating * hypothesis.ev_power_scale * twin.ev_conversion
    if hour_prices is not None and due and opening.ev_connected:
        # Price-aware receding schedule: required now = this hour's share of the
        # cheapest-hours allocation under the DIAGNOSED charger capacity.
        gain = price_aware_allocation(max(0., target - ev_energy), scaled_conversion,
                                      list(hour_prices[:due - local_step]))[0]
    else:
        # Explicit equal-progress receding policy; it does not claim guaranteed
        # future connection, capacity, or full-horizon physical feasibility.
        gain = max(0., target - ev_energy) / (due - local_step) if due and opening.ev_connected else 0.
    ev_minimum = ev_energy + gain
    battery_value = battery_shadow_price(nominal, list(hour_prices[1:])) if hour_prices is not None else 0.
    battery_before = opening.battery_soc * nominal['stationary_battery']['capacity']
    minimum_action = min(1., gain / scaled_conversion) if gain else 0.
    early_action = min(1., max(0., target - ev_energy) / scaled_conversion) if opening.ev_connected else 0.
    ev_actions = sorted({0., minimum_action, early_action})
    thermal = thermal_actions(twin, opening, contract, hypothesis)
    admissible, rejected = [], {}
    for hvac, battery, ev in product(sorted(thermal), (-.5, -.25, 0., .25, .5), ev_actions):
        action = HomeAction(hvac, battery, ev)
        prediction = twin.predict(opening, action, hypothesis, pv_kwh=pv_kwh, load_kwh=load_kwh,
                                  thermal_value=thermal[hvac])
        reason = admit(opening, action, prediction, contract, nominal, ev_minimum_kwh=ev_minimum,
                       allowed_actions=allowed_actions)
        if reason:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        cost = (import_price * max(prediction.grid_kwh, 0) - export_price * max(-prediction.grid_kwh, 0)
                - battery_value * (prediction.battery_kwh - battery_before))
        admissible.append(HomeCandidate(f'action-{len(admissible)}', action, prediction, cost))
    if not admissible:
        return (), dict(status='no_admissible_finite_candidate', rejected=rejected, ev_minimum_kwh=ev_minimum)
    # Four reproducible scheduling alternatives, all subject to the SAME hard
    # guard. Their soft preferences differ; Twin ranking compares their outcomes.
    policies = ('economic', 'battery_reserve', 'early_ev', 'comfort_center')
    candidates = []
    base_cost = np.asarray([row.objective for row in admissible])
    for policy in policies:
        if policy == 'economic':
            objective = base_cost
        elif policy == 'battery_reserve':
            objective = -np.asarray([row.prediction.battery_kwh for row in admissible])
        elif policy == 'early_ev':
            objective = -np.asarray([row.prediction.ev_kwh for row in admissible])
        else:
            center = (contract.comfort_low_c + contract.comfort_high_c) / 2
            objective = np.asarray([abs(row.prediction.temperature_c - center) for row in admissible])
        # Lexicographic optimization avoids arbitrary weighted service/cost sums.
        constraints = [LinearConstraint(np.ones((1, len(admissible))), 1, 1)]
        result = milp(objective, integrality=np.ones(len(admissible)), bounds=Bounds(0, 1),
                      constraints=constraints, options={'time_limit': 5.})
        if result.status != 0 or result.x is None:
            continue
        optimum = float(objective @ result.x)
        if policy != 'economic':
            constraints.append(LinearConstraint(objective[None, :], -np.inf, optimum + 1e-6))
            result = milp(base_cost, integrality=np.ones(len(admissible)), bounds=Bounds(0, 1),
                          constraints=constraints, options={'time_limit': 5.})
            if result.status != 0 or result.x is None:
                continue
        selected = admissible[int(np.argmax(result.x))]
        candidates.append(HomeCandidate(policy, selected.action, selected.prediction, selected.objective))
    return tuple(candidates), dict(status='scheduled' if candidates else 'solver_failure',
                                  rejected=rejected, ev_minimum_kwh=ev_minimum, finite_candidates=len(admissible),
                                  battery_value=battery_value)


def rank_home_candidates(twin, opening, candidates, contract, hypotheses, probabilities, *, pv_kwh, load_kwh, price,
                         ev_minimum_kwh, robust=False, tolerances=None, battery_value=0.):
    """Rank candidates lexicographically by support, EV shortfall, comfort and cost.

    The default aggregates each component by its belief-weighted expectation.
    With robust=True each component is the worst case over every listed
    hypothesis, ignoring the belief. Use it when the diagnosis is uncertain
    (abstain/unknown), so that the renormalized known-cause belief is not
    trusted as if it were a calibrated identification.
    """
    if len(hypotheses) != len(probabilities) or abs(sum(probabilities) - 1) > 1e-8:
        raise ValueError('Inconsistent candidate belief')
    if type(robust) is not bool:
        raise ValueError('robust must be a bool')
    # Tolerance-lexicographic ordering: within each service component,
    # differences smaller than the tolerance are treated as ties so that a
    # negligible expected risk under an unlikely hypothesis cannot outrank a
    # real cost difference. Zero tolerances reproduce strict lexicographic order.
    tolerances = tuple(tolerances or (0., 0., 0.))
    if len(tolerances) != 3 or any(type(t) not in (int, float) or not isfinite(t) or t < 0 for t in tolerances):
        raise ValueError('Expected three non-negative tolerances (support, EV kWh, comfort)')
    scores = []
    for candidate in candidates:
        outcomes = [twin.predict(opening, candidate.action, hypothesis, pv_kwh=pv_kwh, load_kwh=load_kwh)
                    for hypothesis in hypotheses]

        def aggregate(values):
            values = list(values)
            if robust:
                return max(values)
            return sum(weight * value for weight, value in zip(probabilities, values))

        score = tuple(aggregate(values) for values in (
            [float(not outcome.supported) for outcome in outcomes],
            [max(0., ev_minimum_kwh - outcome.ev_kwh)
             if opening.ev_connected else 0. for outcome in outcomes],
            [contract.comfort_loss(outcome.temperature_c) for outcome in outcomes],
            [max(outcome.grid_kwh, 0.) * price
             - (battery_value * (outcome.battery_kwh - opening.battery_soc * twin.nominal['stationary_battery']['capacity'])
                if battery_value else 0.)
             for outcome in outcomes]))
        scores.append((score, candidate.candidate_id))
    remaining = list(scores)
    ordered = []
    while remaining:
        pool = remaining
        for component, tolerance in enumerate(tolerances):
            best = min(row[0][component] for row in pool)
            pool = [row for row in pool if row[0][component] <= best + tolerance + NOISE]
        chosen = min(pool, key=lambda row: (row[0][3], row[0], row[1]))
        ordered.append(chosen[1])
        remaining.remove(chosen)
    return tuple(ordered), {name: score for score, name in scores}
