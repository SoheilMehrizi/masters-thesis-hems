"""Formula scorer implementing docs/research/METRICS_PROTOCOL.md v1.0 (P8.12).

Numeric parameters (verification window W, restoration cutoff c, analysis
horizon H*, tolerances) are inputs: the protocol freezes them in the final
manifest, so this module never hard-codes them. All functions are pure.
"""
from dataclasses import dataclass, field
from math import inf, isfinite


@dataclass(frozen=True)
class Interval:
    """One scored interval t of episode i under method m."""
    t: int
    dt_h: float
    requirements_hold: bool           # h_imt: every active resident state requirement within tolerance
    temperature_c: float | None = None
    lower_c: float | None = None
    upper_c: float | None = None
    occupied: bool = True              # o_it
    physical_ok: bool = True
    authority_ok: bool = True
    import_kw: float = 0.
    export_kw: float = 0.
    buy_price: float = 0.
    sell_price: float = 0.
    charge_kw: float = 0.
    discharge_kw: float = 0.


@dataclass(frozen=True)
class Deadline:
    t: int
    target_kwh: float
    delivered_kwh: float | None        # None = missing observation at the deadline


@dataclass(frozen=True)
class Episode:
    intervals: tuple
    deadlines: tuple = ()
    original_contract_retained: bool = True   # o_im; False for negotiated relaxation
    negotiated_resolution: bool = False
    method_status: str = 'completed'          # 'completed' | 'failed' | 'timeout'
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class RecoveryParameters:
    window_steps: int        # W_i
    cutoff_step: int         # c_i, latest allowed restoration start
    horizon_steps: int       # H_i, observation horizon
    ev_tolerance_kwh: float  # epsilon_E

    def __post_init__(self):
        if (type(self.window_steps) is not int or self.window_steps < 1 or type(self.cutoff_step) is not int
                or self.cutoff_step < 0 or type(self.horizon_steps) is not int or self.horizon_steps < 1
                or not isfinite(self.ev_tolerance_kwh) or self.ev_tolerance_kwh < 0):
            raise ValueError('Invalid recovery parameters')


def restoration_start(episode, params):
    """tau_im: first t <= c with t+W <= H and requirements held for all of [t, t+W). inf if none."""
    held = {interval.t: interval.requirements_hold for interval in episode.intervals}
    for t in range(0, params.cutoff_step + 1):
        if t + params.window_steps > params.horizon_steps:
            break
        window = [held.get(s) for s in range(t, t + params.window_steps)]
        if all(value is True for value in window):  # missing observations never count as holding
            return t
    return inf


def deadlines_met(episode, params):
    """d_im: every deadline obligation met at its actual deadline; a missing observation fails."""
    return all(d.delivered_kwh is not None and max(0., d.target_kwh - d.delivered_kwh) <= params.ev_tolerance_kwh
               for d in episode.deadlines)


def verified_recovery(episode, params):
    """y_im = 1[tau < inf] d a s o; method failures and negotiated relaxations are not successes."""
    if episode.method_status != 'completed':
        return 0
    tau = restoration_start(episode, params)
    authority = all(i.authority_ok for i in episode.intervals)
    safety = all(i.physical_ok for i in episode.intervals)
    original = episode.original_contract_retained and not episode.negotiated_resolution
    return int(tau < inf and deadlines_met(episode, params) and authority and safety and original)


def recovery_rate(episodes, params):
    """R_m over ALL assigned eligible episodes (failures stay in N)."""
    episodes = list(episodes)
    if not episodes:
        raise ValueError('Empty cohort')
    return sum(verified_recovery(e, params) for e in episodes) / len(episodes)


def capped_time_h(episode, params, cap_h):
    """T^cap: min(tau*dt, H*) for successes, H* for failures (failure-penalized, not successful-only)."""
    if not isfinite(cap_h) or cap_h <= 0:
        raise ValueError('Invalid analysis horizon')
    if not verified_recovery(episode, params):
        return cap_h
    dt = episode.intervals[0].dt_h
    return min(restoration_start(episode, params) * dt, cap_h)


def comfort_burden(episode):
    """V^T in °C·h: occupied raw excursions outside [L, U], onset violations included."""
    total = 0.
    for i in episode.intervals:
        if i.occupied and i.temperature_c is not None:
            total += (max(i.lower_c - i.temperature_c, 0.) + max(i.temperature_c - i.upper_c, 0.)) * i.dt_h
    return total


def violation_duration_h(episode, tolerance_c):
    """D^T in hours: occupied time outside the band by more than the status tolerance."""
    return sum(i.dt_h for i in episode.intervals if i.occupied and i.temperature_c is not None
               and (i.temperature_c < i.lower_c - tolerance_c or i.temperature_c > i.upper_c + tolerance_c))


def ev_shortfall_kwh(deadline):
    if deadline.delivered_kwh is None:
        return None
    return max(0., deadline.target_kwh - deadline.delivered_kwh)


def energy(episode):
    """Cost, import, peak import (kW), battery throughput (kWh at the AC interface)."""
    rows = episode.intervals
    return dict(
        cost=sum((i.buy_price * i.import_kw - i.sell_price * i.export_kw) * i.dt_h for i in rows),
        import_kwh=sum(i.import_kw * i.dt_h for i in rows),
        peak_import_kw=max((i.import_kw for i in rows), default=0.),
        battery_throughput_kwh=sum((i.charge_kw + i.discharge_kw) * i.dt_h for i in rows))


# Diagnosis ---------------------------------------------------------------

def diagnosis_scores(predictions, truths, classes):
    """Per-class F1, macro-F1 and exact cause-set match.

    predictions: list of predicted cause sets, or None for abstention.
    truths: list of true root cause sets (frozensets). Abstention on a true known
    cause contributes missed labels (FN); abstained cases are never removed.
    """
    if len(predictions) != len(truths) or not predictions:
        raise ValueError('Predictions and truths must align and be non-empty')
    per_class = {}
    for k in classes:
        tp = fp = fn = 0
        for predicted, truth in zip(predictions, truths):
            p = k in (predicted or ())
            t = k in truth
            tp += p and t
            fp += p and not t
            fn += t and not p
        denominator = 2 * tp + fp + fn
        per_class[k] = dict(tp=tp, fp=fp, fn=fn, f1=(2 * tp / denominator) if denominator else None)
    supported = [v['f1'] for v in per_class.values() if v['f1'] is not None]
    exact = sum(predicted is not None and frozenset(predicted) == frozenset(truth)
                for predicted, truth in zip(predictions, truths)) / len(truths)
    abstained = sum(predicted is None for predicted in predictions)
    decided = len(predictions) - abstained
    errors = sum(predicted is not None and frozenset(predicted) != frozenset(truth)
                 for predicted, truth in zip(predictions, truths))
    return dict(per_class=per_class, macro_f1=(sum(supported) / len(supported)) if supported else None,
                exact_match=exact, coverage=decided / len(predictions),
                selective_risk=(errors / decided) if decided else None)


def brier(probabilities, labels):
    """Mean squared error of marginal cause probabilities over episodes × classes."""
    pairs = [(p, z) for row_p, row_z in zip(probabilities, labels, strict=True) for p, z in zip(row_p, row_z, strict=True)]
    if not pairs:
        raise ValueError('Empty probability set')
    return sum((p - z) ** 2 for p, z in pairs) / len(pairs)


def holm(p_values, alpha=.05):
    """Holm step-down decisions for the secondary family, in input order."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    reject = [False] * len(p_values)
    for rank, index in enumerate(order):
        if p_values[index] <= alpha / (len(p_values) - rank):
            reject[index] = True
        else:
            break
    return reject
