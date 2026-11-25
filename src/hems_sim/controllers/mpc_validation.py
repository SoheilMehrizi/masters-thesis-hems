"""Independent checks on physical dispatch and the first simulator command."""

from math import isclose, isfinite

from .mpc import initial_conflict
from .rule_based import ACTION_NAMES, CHARGER, HVAC, STORAGE


TOLERANCE = 1e-6


def predict_interval(model, interval, state, heat, cool, charge, discharge, ev_power):
    """Recompute grid flow and next state from the proposed device powers."""
    temp, battery, ev = state
    net = interval.fixed_load_kw - interval.pv_kw + heat + cool + charge - discharge + ev_power
    temp += ((1 - model.retention) * (interval.outdoor_c - temp)
             + model.heating_c_per_kwh * heat - model.cooling_c_per_kwh * cool)
    battery += charge * model.battery_charge_efficiency - discharge / model.battery_discharge_efficiency
    ev += ev_power * model.ev_efficiency
    return net, (temp, battery, ev)


def validate_plan(request, plan):
    """Recalculate balances from the dispatch, without using solver matrices."""
    if plan.request != request:
        return 'stale request'
    if (plan.status not in ('optimal', 'proposed') or len(plan.rows) != len(request.intervals)
            or plan.cost is None or not isfinite(plan.cost)):
        return 'missing complete candidate schedule'
    if initial_conflict(request):
        return 'current requirement violation'
    if request.ev_deadline is not None and request.ev_deadline > request.step + len(plan.rows):
        return 'deadline beyond schedule'

    model = request.model
    temp, battery, ev = request.temperature_c, request.battery_energy_kwh, request.ev_energy_kwh
    cost = 0.0
    for index, (row, interval) in enumerate(zip(plan.rows, request.intervals, strict=True)):
        if row.step != interval.step:
            return 'wrong dispatch interval'
        power = (row.heating_kw, row.cooling_kw, row.charge_kw, row.discharge_kw,
                 row.ev_kw, row.import_kw, row.export_kw)
        limits = (model.heating_kw if interval.hvac_allowed else 0,
                  model.cooling_kw if interval.hvac_allowed else 0,
                  model.battery_kw if interval.battery_allowed else 0,
                  model.battery_kw if interval.battery_allowed else 0,
                  model.ev_kw if interval.ev_connected and
                  (request.ev_deadline is None or row.step < request.ev_deadline) else 0,
                  float('inf'), float('inf'))
        if any(not isfinite(value) or not -TOLERANCE <= value <= limit + TOLERANCE
               for value, limit in zip(power, limits, strict=True)):
            return 'dispatch power or authority violation'
        if any(min(a, b) > TOLERANCE for a, b in (
                (row.heating_kw, row.cooling_kw), (row.charge_kw, row.discharge_kw), (row.import_kw, row.export_kw))):
            return 'opposing modes active'
        net, (temp, battery, ev) = predict_interval(model, interval, (temp, battery, ev), *power[:5])
        if not all(isfinite(value) for value in (net, temp, battery, ev)):
            return 'nonfinite dispatch prediction'
        if not isclose(row.import_kw - row.export_kw, net, abs_tol=TOLERANCE, rel_tol=0):
            return 'power imbalance'

        if not all(isclose(actual, predicted, rel_tol=0, abs_tol=TOLERANCE)
                   for actual, predicted in zip((temp, battery, ev),
                                                (row.temperature_c, row.battery_kwh, row.ev_kwh), strict=True)):
            return 'inconsistent state prediction'
        band = request.comfort[index + 1]
        if band and not band[0] - TOLERANCE <= temp <= band[1] + TOLERANCE:
            return 'predicted comfort violation'
        if not (-TOLERANCE <= battery <= model.battery_kwh + TOLERANCE
                and -TOLERANCE <= ev <= model.ev_kwh + TOLERANCE):
            return 'predicted storage bounds violation'
        if row.step + 1 == request.ev_deadline and ev < request.ev_target_kwh - TOLERANCE:
            return 'predicted EV target missed'
        cost += interval.import_price * row.import_kw - interval.export_price * row.export_kw
    return '' if isclose(cost, plan.cost, rel_tol=0, abs_tol=TOLERANCE) else 'cost mismatch'


def first_command(request, plan):
    """Return one validated command, or a zero-command fallback with its reason."""
    if plan.request != request:
        reason = 'stale request'
    elif plan.status in ('optimal', 'proposed'):
        reason = validate_plan(request, plan)
    else:
        reason = f'{plan.status}: {plan.detail}'
    if reason:
        # Zero normalized actuation satisfies command power, mode and authority
        # bounds even when the resident requirements are currently infeasible.
        return dict.fromkeys(ACTION_NAMES, 0.0), reason
    row = plan.rows[0]
    model = request.model
    hvac = row.heating_kw / model.heating_kw - row.cooling_kw / model.cooling_kw
    storage = (row.charge_kw - row.discharge_kw) / model.battery_kw
    ev = row.ev_kw / model.ev_kw
    commands = {HVAC: max(-1.0, min(1.0, hvac)),
                STORAGE: max(-1.0, min(1.0, storage)), CHARGER: max(0.0, min(1.0, ev))}
    interval = request.intervals[0]
    ev_allowed = interval.ev_connected and (request.ev_deadline is None or request.step < request.ev_deadline)
    for name, allowed in ((HVAC, interval.hvac_allowed), (STORAGE, interval.battery_allowed),
                          (CHARGER, ev_allowed)):
        if not allowed:
            commands[name] = 0.0
    return commands, ''
