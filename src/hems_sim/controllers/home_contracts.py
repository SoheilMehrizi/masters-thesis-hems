"""Explicit whole-home contracts and observed outcomes for development runs."""
from dataclasses import dataclass
from math import isfinite
import json
from .agent_workflow import Snapshot


@dataclass(frozen=True)
class HomeDecisionSnapshot(Snapshot):
    context_json: str = '{}'

    def __post_init__(self):
        super().__post_init__()
        if len(self.context_json) > 100000:
            raise ValueError('Home decision context exceeds budget')
        context = json.loads(self.context_json)
        if not isinstance(context, dict) or set(context) - {'contract', 'diagnosis', 'twin_ranking', 'candidate_outcomes',
                                                                'objective', 'candidate_scores'}:
            raise ValueError('Unsupported home decision context')


@dataclass(frozen=True)
class HomeContract:
    version: int = 1
    comfort_low_c: float = 22.5
    comfort_high_c: float = 23.5
    ev_target_soc: float = .8
    # Local boundary offsets are declared intentions, not read from future rows.
    ev_deadlines: tuple[int, ...] = (31, 55)
    battery_min_soc: float = 0.
    battery_max_soc: float = 1.
    import_limit_kw: float | None = None
    verification_steps: int = 3

    def __post_init__(self):
        if (type(self.version) is not int or self.version < 1
                or not all(isfinite(x) for x in (self.comfort_low_c, self.comfort_high_c, self.ev_target_soc,
                                                self.battery_min_soc, self.battery_max_soc))
                or self.comfort_low_c >= self.comfort_high_c
                or not 0 <= self.ev_target_soc <= 1
                or not 0 <= self.battery_min_soc < self.battery_max_soc <= 1
                or not isinstance(self.ev_deadlines, tuple)
                or any(type(t) is not int or t <= 0 for t in self.ev_deadlines)
                or tuple(sorted(set(self.ev_deadlines))) != self.ev_deadlines
                or type(self.verification_steps) is not int or self.verification_steps < 1
                or (self.import_limit_kw is not None and
                    (not isfinite(self.import_limit_kw) or self.import_limit_kw <= 0))):
            raise ValueError('Invalid confirmed whole-home contract')

    def comfort_loss(self, temperature):
        return max(self.comfort_low_c - temperature, 0., temperature - self.comfort_high_c)


# EV deadline tolerance in kWh (METRICS_PROTOCOL epsilon_E = 0.01 kWh), shared by the
# runtime, the executor's verification and the episode summary (fix 2026-12-04).
EV_TOLERANCE_KWH = .01


def summarize_observed(rows, contract, *, end_step, handover_violated, recoverability='undetermined'):
    """Never equate dispatch acceptance, model feasibility, or last-step success with recovery."""
    if recoverability not in ('recoverable', 'infeasible', 'undetermined'):
        raise ValueError('Unknown independent recoverability status')
    observed = [row for row in rows if row['scored']]
    if len({row['local_step'] for row in observed}) != len(observed):
        raise ValueError('Duplicate observed interval')
    deadlines = {row['local_step'] + 1: row['ev_shortfall_kwh'] for row in observed
                 if row['local_step'] + 1 in contract.ev_deadlines}
    expected = {t for t in contract.ev_deadlines if observed and observed[0]['local_step'] < t <= end_step}
    window = observed[-contract.verification_steps:]
    complete = (len(window) == contract.verification_steps
                and [r['local_step'] for r in window] == list(range(end_step - len(window), end_step)))
    verified = bool(complete and all(r['comfort_degree_hours'] <= 1e-5 and r['physical_ok']
                                    and r['authority_ok'] for r in window)
                    and set(deadlines) == expected and all(v is not None and v <= EV_TOLERANCE_KWH for v in deadlines.values())
                    and all(r['physical_ok'] and r['authority_ok'] for r in observed))
    eligible = handover_violated and recoverability == 'recoverable'
    return dict(observed_contract_restored=verified,
                verified_recovery=verified if eligible else None,
                recovery_eligibility=recoverability if handover_violated else 'no_violating_handover',
                verification_complete=complete, assigned=True,
                comfort_degree_hours=sum(row['comfort_degree_hours'] for row in observed),
                comfort_violation_intervals=sum(row['comfort_degree_hours'] > 1e-5 for row in observed),
                ev_deadline_shortfalls_kwh=deadlines,
                physical_violation_intervals=sum(not row['physical_ok'] for row in observed),
                authority_violation_intervals=sum(not row['authority_ok'] for row in observed),
                import_kwh=sum(max(row['grid_kwh'], 0) for row in observed),
                export_kwh=sum(max(-row['grid_kwh'], 0) for row in observed),
                energy_cost=sum(row['energy_cost'] for row in observed),
                fallback_intervals=sum(row['fallback'] is not None for row in observed))
