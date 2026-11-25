"""Simulated delivery and independent acceptance of a one-step fixture plan."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class ChargePlan:
    preference_version: int
    plan_version: int
    step: int
    charge_fraction: float


@dataclass(frozen=True)
class Delivery:
    plan: ChargePlan
    available_at: int | None

    def receive(self, step):
        return self.plan if self.available_at == step else None


def validate_charge(plan, *, step, preference_version, plan_version, connected):
    """Return the validated charge action or the fixture's zero-charge fallback."""
    if plan is None:
        return 0., 'missing'
    if plan.plan_version != plan_version or plan.preference_version != preference_version:
        return 0., 'stale_version'
    if plan.step != step:
        return 0., 'wrong_interval'
    if not isfinite(plan.charge_fraction) or not 0 <= plan.charge_fraction <= 1:
        return 0., 'invalid_action'
    if plan.charge_fraction > 0 and not connected:
        return 0., 'unavailable'
    return plan.charge_fraction, 'accepted'
