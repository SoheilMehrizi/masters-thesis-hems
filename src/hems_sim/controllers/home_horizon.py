"""Bounded multi-hour look-ahead and conditional multi-step home plans (H-S1).

The Twin is a one-hour model. A K-hour rollout chains it under explicit
assumptions, all declared here and recorded with every plan:

* exogenous thermal features (outdoor temperature, irradiance, occupancy),
  PV and fixed load persist from the last completed interval (the same
  persistence forecast the one-hour planner uses); no data rows are read;
* the EV stays connected for the horizon unless a deadline inside it ends
  the session;
* prices come only from the published tariff schedule.

The rollout never mutates the Twin: it copies the recurrent history and
hidden state and advances its own copies. A committed plan is executed one
step at a time through the shared executor; every step is re-admitted on
fresh sensors and is dispatched only if the previous step was verified on
the measured outcome and the plan's evidence preconditions still hold.
"""
from dataclasses import dataclass, replace
from math import isfinite

from hems_sim.controllers.rule_based import TEMPERATURE, OUTDOOR
from hems_sim.simulation.home_observations import nominal_cop
from hems_sim.twins.home import HomeAction
from .home_planning import NOISE

ASSUMPTIONS = ('persistence_exogenous_features', 'persistence_pv_load', 'ev_connected_until_deadline',
               'published_tariff_only')


@dataclass(frozen=True)
class HorizonState:
    temperature_c: float
    battery_soc: float
    ev_soc: float


@dataclass(frozen=True)
class SequenceScore:
    unsupported: float
    ev_shortfall_kwh: float
    comfort_dh: float
    cost: float
    states: tuple[HorizonState, ...]


def thermal_rollout(thermal, opening, demands, *, offset_c=0.):
    """Predicted indoor temperature after each hour of (heating_kw, cooling_kw) demands.

    Returns None if the recurrent window is not yet warm. The caller's Twin
    history and hidden state are left unchanged.
    """
    if opening.step != thermal.next_step:
        raise ValueError('Thermal Twin cutoff mismatch')
    reference = thermal.reference
    nominal = reference.nominal_parameters()
    history = list(thermal._history)
    hidden = thermal._hidden
    names, count = reference.feature_names, reference.lookback
    exogenous = dict(opening.thermal_features)
    temperatures = []
    for heating_kw, cooling_kw in demands:
        if min(heating_kw, cooling_kw) < 0 or min(heating_kw, cooling_kw) > 0:
            raise ValueError('Invalid heat/cool combination')
        features = dict(exogenous)
        for mode, power in (('heating', heating_kw), ('cooling', cooling_kw)):
            features[mode + '_demand'] = power * nominal_cop(nominal['hvac_' + mode], features[OUTDOOR],
                                                             heating=mode == 'heating')
        if len(history) < count:
            return None
        indoor = history[-count:]
        present = [*history[-count + 1:], features]
        window = [[past[TEMPERATURE] if name == TEMPERATURE else now[name] for name in names]
                  for past, now in zip(indoor, present, strict=True)]
        temperature, hidden = reference.recurrent_window(window, hidden)
        row = dict(features)
        row[TEMPERATURE] = temperature
        history = [*history, row][-count:]
        temperatures.append(temperature + offset_c)
    return temperatures


def continuations(first, steps, follow_levels=()):
    """Bounded continuations of a first-hour command: hold it, or switch the
    HVAC command to one of a small set of levels for the remaining hours
    (battery and EV commands held). Every hour is still re-admitted at dispatch."""
    hold = (first,) * steps
    out = [hold]
    for level in follow_levels:
        if level != first.hvac and steps > 1:
            out.append((first,) + (replace(first, hvac=level),) * (steps - 1))
    return out


def score_sequence(twin, opening, actions, hypothesis, contract, *, local_step, pv_kwh, load_kwh, prices,
                   ev_minimum_kwh, battery_value=0.):
    """Lexicographic components summed over the horizon under one hypothesis."""
    nominal = twin.nominal
    demands = [(max(a.hvac, 0.) * nominal['hvac_heating']['nominal_power'] * hypothesis.heating_scale,
                max(-a.hvac, 0.) * nominal['hvac_cooling']['nominal_power'] * hypothesis.cooling_scale)
               for a in actions]
    temperatures = thermal_rollout(twin.thermal, opening, demands, offset_c=hypothesis.thermal_offset_c)
    if temperatures is None:
        return None
    capacity = nominal['ev_battery']['capacity']
    storage = nominal['stationary_battery']['capacity']
    state = opening
    unsupported = shortfall = comfort = cost = 0.
    states = []
    for k, (action, temperature) in enumerate(zip(actions, temperatures)):
        outcome = twin.predict(state, action, hypothesis, pv_kwh=pv_kwh, load_kwh=load_kwh, thermal_value=temperature)
        unsupported += float(not outcome.supported)
        if k == 0 and state.ev_connected:
            shortfall += max(0., ev_minimum_kwh - outcome.ev_kwh)
        if state.ev_connected and local_step + k + 1 in contract.ev_deadlines:
            shortfall += max(0., contract.ev_target_soc * capacity - outcome.ev_kwh)
        comfort += contract.comfort_loss(outcome.temperature_c)
        cost += max(outcome.grid_kwh, 0.) * prices[k]
        if battery_value:
            cost -= battery_value * (outcome.battery_kwh - state.battery_soc * storage)
        after = HorizonState(outcome.temperature_c, outcome.battery_kwh / storage, min(outcome.ev_kwh / capacity, 1.))
        states.append(after)
        connected = state.ev_connected and local_step + k + 1 not in contract.ev_deadlines
        state = replace(state, step=state.step + 1, temperature_c=after.temperature_c, battery_soc=after.battery_soc,
                        ev_soc=after.ev_soc if state.ev_connected else state.ev_soc, ev_connected=connected,
                        meters=(), meter_source_step=None)
    return SequenceScore(unsupported, shortfall, comfort, cost, tuple(states))


def rank_sequences(twin, opening, candidates, contract, hypotheses, probabilities, *, steps, local_step, pv_kwh,
                   load_kwh, prices, ev_minimum_kwh, robust=False, battery_value=0., follow_levels=()):
    """Rank first-hour candidates by their best K-hour bounded continuation.

    Returns (ranking, scores, sequences); ties use the same floating-point
    tolerance as the one-hour ranking.
    """
    if type(steps) is not int or not 1 <= steps <= 6 or len(prices) < steps:
        raise ValueError('Invalid plan horizon')
    if len(hypotheses) != len(probabilities) or abs(sum(probabilities) - 1) > 1e-8:
        raise ValueError('Inconsistent candidate belief')
    rows, sequences = [], {}
    map_index = max(range(len(probabilities)), key=lambda i: probabilities[i])

    def aggregate(values):
        values = list(values)
        return max(values) if robust else sum(w * v for w, v in zip(probabilities, values))

    for candidate in candidates:
        best = None
        for actions in continuations(candidate.action, steps, follow_levels):
            per = [score_sequence(twin, opening, actions, h, contract, local_step=local_step, pv_kwh=pv_kwh,
                                  load_kwh=load_kwh, prices=prices, ev_minimum_kwh=ev_minimum_kwh,
                                  battery_value=battery_value) for h in hypotheses]
            if any(s is None for s in per):
                return None
            score = tuple(aggregate(getattr(s, field) for s in per)
                          for field in ('unsupported', 'ev_shortfall_kwh', 'comfort_dh', 'cost'))
            if not all(isfinite(v) for v in score):
                raise ValueError('Nonfinite horizon score')
            if best is None or _better(score, best[0]):
                best = (score, actions, per[map_index].states)
        sequences[candidate.candidate_id] = (best[1], best[2])
        rows.append((best[0], candidate.candidate_id))
    ordered, remaining = [], list(rows)
    while remaining:
        pool = remaining
        for component in range(3):
            best = min(row[0][component] for row in pool)
            pool = [row for row in pool if row[0][component] <= best + NOISE]
        chosen = min(pool, key=lambda row: (row[0][3], row[0], row[1]))
        ordered.append(chosen[1])
        remaining.remove(chosen)
    return tuple(ordered), {name: score for score, name in rows}, sequences


def _better(score, incumbent):
    for a, b in zip(score[:3], incumbent[:3]):
        if a < b - NOISE:
            return True
        if a > b + NOISE:
            return False
    return score[3] < incumbent[3] - NOISE


def preconditions_hold(opening, expected, *, temperature_tolerance_c, soc_tolerance):
    """Evidence precondition for the next committed step: the measured state
    must be within tolerance of the state the plan predicted for it."""
    return (abs(opening.temperature_c - expected.temperature_c) <= temperature_tolerance_c
            and abs(opening.battery_soc - expected.battery_soc) <= soc_tolerance
            and (not opening.ev_connected or abs(opening.ev_soc - expected.ev_soc) <= soc_tolerance))
