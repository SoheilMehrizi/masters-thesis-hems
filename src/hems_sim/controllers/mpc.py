"""One-hour mixed-integer scheduling model for the development HEMS baseline."""

from dataclasses import dataclass
from math import isfinite

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


@dataclass(frozen=True)
class Model:
    version: str
    retention: float
    heating_c_per_kwh: float
    cooling_c_per_kwh: float
    heating_kw: float
    cooling_kw: float
    battery_kw: float
    battery_kwh: float
    battery_charge_efficiency: float
    battery_discharge_efficiency: float
    ev_kw: float
    ev_kwh: float
    ev_efficiency: float

    def __post_init__(self):
        efficiencies = (self.battery_charge_efficiency, self.battery_discharge_efficiency, self.ev_efficiency)
        positive = (self.heating_c_per_kwh, self.cooling_c_per_kwh, self.heating_kw, self.cooling_kw,
                    self.battery_kw, self.battery_kwh, self.ev_kw, self.ev_kwh)
        if (not self.version or not 0 <= self.retention <= 1
                or not all(isfinite(v) and v > 0 for v in positive)
                or not all(0 < v <= 1 for v in efficiencies)):
            raise ValueError('Invalid model coefficients or nominal limits')


@dataclass(frozen=True)
class Interval:
    step: int
    outdoor_c: float
    fixed_load_kw: float
    pv_kw: float
    import_price: float
    export_price: float = 0.0
    hvac_allowed: bool = True
    battery_allowed: bool = True
    ev_connected: bool = False  # Observed for the first interval, declared for future ones.

    def __post_init__(self):
        nonnegative = (self.fixed_load_kw, self.pv_kw, self.import_price, self.export_price)
        if not isfinite(self.outdoor_c) or not all(isfinite(v) and v >= 0 for v in nonnegative):
            raise ValueError('Invalid forecast or tariff value')


@dataclass(frozen=True)
class Request:
    step: int
    preference_version: int
    forecast_version: str
    forecast_issue_step: int
    model: Model
    temperature_c: float
    battery_energy_kwh: float
    ev_energy_kwh: float
    intervals: tuple[Interval, ...]
    comfort: tuple[tuple[float, float] | None, ...]  # State boundaries, including present and terminal.
    ev_deadline: int | None = None
    ev_target_kwh: float | None = None

    def __post_init__(self):
        steps = tuple(row.step for row in self.intervals)
        if (not steps or steps != tuple(range(self.step, self.step + len(steps)))
                or len(self.comfort) != len(steps) + 1):
            raise ValueError('Expected consecutive intervals and one band per state boundary')
        if self.preference_version < 1 or not self.forecast_version or self.forecast_issue_step > self.step:
            raise ValueError('Missing contract or forecast unavailable at decision time')
        for band in self.comfort:
            if band is not None:
                low, high = band
                if not (isfinite(low) and isfinite(high) and low <= high):
                    raise ValueError('Invalid confirmed comfort band')
        if (not isfinite(self.temperature_c) or not 0 <= self.battery_energy_kwh <= self.model.battery_kwh
                or not 0 <= self.ev_energy_kwh <= self.model.ev_kwh):
            raise ValueError('Invalid initial state')
        if (self.ev_deadline is None) != (self.ev_target_kwh is None):
            raise ValueError('EV target requires a deadline and vice versa')
        if self.ev_deadline is not None and (
                self.ev_deadline < self.step or not 0 <= self.ev_target_kwh <= self.model.ev_kwh):
            raise ValueError('Invalid EV target or deadline')
        # One planned charging session per solve. The initial EV estimate applies
        # to that session, including an explicitly declared future arrival SOC.
        connected = [row.step for row in self.intervals if row.ev_connected]
        if connected and connected != list(range(connected[0], connected[-1] + 1)):
            raise ValueError('A new EV session requires a fresh arrival state')


@dataclass(frozen=True)
class Dispatch:
    step: int
    heating_kw: float
    cooling_kw: float
    charge_kw: float
    discharge_kw: float
    ev_kw: float
    import_kw: float
    export_kw: float
    temperature_c: float
    battery_kwh: float
    ev_kwh: float


@dataclass(frozen=True)
class Plan:
    status: str
    request: Request
    rows: tuple[Dispatch, ...] = ()
    cost: float | None = None
    detail: str = ''
    future_compliance_feasible: bool | None = None


def initial_conflict(request):
    band = request.comfort[0]
    if band is not None and not band[0] <= request.temperature_c <= band[1]:
        return 'Comfort band already violated at the decision boundary'
    if request.ev_deadline == request.step and request.ev_energy_kwh < request.ev_target_kwh:
        return 'EV deadline already reached below target'
    return ''


def solve(request):
    """Minimize net electricity cost with strict confirmed requirements."""
    conflict = initial_conflict(request)
    if request.ev_deadline == request.step and request.ev_energy_kwh < request.ev_target_kwh:
        return Plan('current_violation', request, detail=conflict)
    n = len(request.intervals)
    if request.ev_deadline is not None and request.ev_deadline > request.step + n:
        if conflict:
            return Plan('current_violation', request, detail=conflict + '; incomplete EV lookahead')
        return Plan('needs_lookahead', request, detail='Forecast and declared availability must reach the EV deadline')

    model = request.model
    h, c, ch, dis, ev, imp, exp, temp, bat, soc, hvac_mode, bat_mode, grid_mode = range(13)
    width = 13
    lb = np.zeros(n * width)
    ub = np.full(n * width, np.inf)
    objective = np.zeros(n * width)
    integer = np.zeros(n * width, dtype=int)
    constraints, lower, upper = [], [], []

    def constrain(coefficients, lo, hi):
        row = np.zeros(n * width)
        for index, value in coefficients.items():
            row[index] = value
        constraints.append(row)
        lower.append(lo)
        upper.append(hi)

    for t, row in enumerate(request.intervals):
        j = t * width
        heat = model.heating_kw if row.hvac_allowed else 0.0
        cool = model.cooling_kw if row.hvac_allowed else 0.0
        storage = model.battery_kw if row.battery_allowed else 0.0
        charging = model.ev_kw if row.ev_connected and (
            request.ev_deadline is None or row.step < request.ev_deadline) else 0.0
        import_limit = row.fixed_load_kw + max(heat, cool) + storage + charging
        export_limit = row.pv_kw + storage
        ub[j:j + width] = (heat, cool, storage, storage, charging, import_limit, export_limit,
                           np.inf, model.battery_kwh, model.ev_kwh, 1, 1, 1)
        lb[j + temp], ub[j + temp] = request.comfort[t + 1] or (-np.inf, np.inf)
        if row.step + 1 == request.ev_deadline:
            lb[j + soc] = request.ev_target_kwh
        objective[j + imp], objective[j + exp] = row.import_price, -row.export_price
        integer[j + hvac_mode:j + width] = 1
        for left, right, mode, a, b in (
            (h, c, hvac_mode, heat, cool), (ch, dis, bat_mode, storage, storage),
            (imp, exp, grid_mode, import_limit, export_limit),
        ):
            constrain({j + left: 1, j + mode: -a}, -np.inf, 0)
            constrain({j + right: 1, j + mode: b}, -np.inf, b)
        net = row.fixed_load_kw - row.pv_kw
        constrain({j + imp: 1, j + exp: -1, j + h: -1, j + c: -1,
                   j + ch: -1, j + dis: 1, j + ev: -1}, net, net)

        for state, terms, retain, baseline, initial in (
            (temp, {j + h: -model.heating_c_per_kwh, j + c: model.cooling_c_per_kwh},
             model.retention, (1 - model.retention) * row.outdoor_c, request.temperature_c),
            (bat, {j + ch: -model.battery_charge_efficiency, j + dis: 1 / model.battery_discharge_efficiency},
             1, 0, request.battery_energy_kwh),
            (soc, {j + ev: -model.ev_efficiency}, 1, 0, request.ev_energy_kwh),
        ):
            terms[j + state] = 1
            if t:
                terms[j - width + state] = -retain
            else:
                baseline += retain * initial
            constrain(terms, baseline, baseline)

    result = milp(objective, integrality=integer, bounds=Bounds(lb, ub),
                  constraints=LinearConstraint(np.asarray(constraints), lower, upper),
                  options={'time_limit': 5.0})
    if conflict:
        # Assess whether all remaining active boundaries can be met, retaining
        # the already-realized violation and keeping this assessment non-executable.
        feasible = result.status == 0 if result.status in (0, 2) and any(request.comfort[1:]) else None
        return Plan('current_violation', request, detail=conflict, future_compliance_feasible=feasible)
    if result.status != 0:
        return Plan('infeasible' if result.status == 2 else 'solver_failure', request, detail=result.message)
    rows = tuple(Dispatch(row.step, *map(float, result.x[t * width:t * width + 10]))
                 for t, row in enumerate(request.intervals))
    return Plan('optimal', request, rows, float(result.fun))
