"""Evaluate hypothetical plans against the same isolated Twin snapshot."""

from dataclasses import dataclass
from math import isfinite

import numpy as np

from .operational import BatteryPrediction, battery_transfer
from .reference import Evidence, INDOOR, TemperaturePrediction
from .residuals import digest
from .synchronization import BATTERY_SOC, OUTDOOR


HVAC_DEMAND = {'heating_demand', 'cooling_demand'}


@dataclass(frozen=True)
class PlanStep:
    step: int
    battery_terminal_kwh: float = 0.0
    thermal_features: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True)
class HypotheticalPlan:
    issued_step: int
    preference_version: int
    forecast_version: str
    assumption_source: str
    steps: tuple[PlanStep, ...]


@dataclass(frozen=True)
class RolloutStep:
    step: int
    thermal: TemperaturePrediction
    battery: BatteryPrediction


@dataclass(frozen=True)
class RolloutResult:
    episode_id: str
    snapshot_sha256: str
    plan_sha256: str
    forecast_sha256: str | None
    reference: tuple[RolloutStep, ...]
    operational: tuple[RolloutStep, ...]


def _validate(frame, plan, reference, operational):
    origin = frame.decision_step
    if (not frame.episode_id or type(plan.issued_step) is not int or
            not frame.episode_start <= plan.issued_step <= origin
            or type(plan.preference_version) is not int or plan.preference_version < 1
            or not plan.forecast_version or not plan.assumption_source):
        raise ValueError('Plan requires an eligible issue time and provenance')
    if (not isinstance(plan.steps, tuple) or not plan.steps or
            tuple(row.step for row in plan.steps) != tuple(range(origin, origin + len(plan.steps)))
            or origin + len(plan.steps) > frame.episode_end):
        raise ValueError('Plan must cover consecutive intervals inside the episode')
    if (frame.reference != frame.operational.thermal or frame.reference.decision_step != origin
            or frame.reference != reference.snapshot(origin, frame.reference.evidence)
            or frame.operational != operational.snapshot(origin, frame.reference.evidence,
                                                          version_id=frame.operational.version_id)):
        raise ValueError('Inconsistent Twin starting snapshots')
    if frame.forecast and (frame.forecast.issue_step > origin
                           or any(step <= origin for step, _ in frame.forecast.rows)):
        raise ValueError('Forecast is unavailable at rollout origin')
    allowed = set(reference.feature_names) - {INDOOR, OUTDOOR}
    for row in plan.steps:
        features = dict(row.thermal_features)
        if (type(row.step) is not int or not isfinite(row.battery_terminal_kwh)
                or len(features) != len(row.thermal_features) or set(features) - allowed
                or not all(isfinite(value) for value in features.values())):
            raise ValueError('Invalid hypothetical terminal transfer or thermal features')
        for name, value in features.items():
            if name.endswith(('_sin', '_cos')) and not -1 <= value <= 1:
                raise ValueError('Invalid hypothetical calendar encoding')
            if not name.endswith(('_sin', '_cos')) and value < 0:
                raise ValueError('Invalid hypothetical physical feature')


def rollout(frame, plan, reference, operational):
    """Replay a bounded plan twice using only its frozen inputs and explicit assumptions."""
    _validate(frame, plan, reference, operational)
    origin = frame.decision_step
    battery = reference.nominal_parameters()['stationary_battery']
    curve = np.asarray(battery['capacity_power_curve']).T
    forecast = ({} if frame.forecast is None else
                {step: dict(values)['outdoor_temperature_c'] for step, values in frame.forecast.rows})
    opening = frame.battery
    fresh = (opening is not None and opening.measured_soc.channel == BATTERY_SOC
             and opening.measured_soc.source_step == opening.measured_soc.available_at == origin
             and opening.nominal_capacity_kwh == battery['capacity']
             and opening.energy_kwh == opening.measured_soc.value * battery['capacity']
             and opening.settled_step == (None if origin == frame.episode_start else origin - 1))

    def evaluate(twin, version_id, *, operational_model):
        history = {(value.channel, value.step): value for value in frame.reference.evidence}
        energy = opening.energy_kwh if fresh else None
        battery_status = 'missing_initial_evidence'
        output = []
        for interval in plan.steps:
            step = interval.step
            for channel, value in interval.thermal_features:
                key = (channel, step)
                if key not in history or channel in HVAC_DEMAND:
                    history[key] = Evidence(channel, step, plan.issued_step, value,
                                            plan.assumption_source, 'declared')
            if step in forecast:
                history[OUTDOOR, step] = Evidence(OUTDOOR, step, frame.forecast.issue_step, forecast[step],
                                                  plan.forecast_version, 'estimate')

            if operational_model:
                snapshot = twin.snapshot(step, history.values(), version_id=version_id)
                thermal = twin.predict_temperature(snapshot, version_id=version_id)
            else:
                snapshot = twin.snapshot(step, history.values())
                thermal = twin.predict_temperature(snapshot)
            if thermal.temperature_c is not None:
                history[INDOOR, step] = Evidence(INDOOR, step, step + 1, thermal.temperature_c,
                                                version_id, 'estimate')

            if energy is None:
                storage = BatteryPrediction(battery_status, version_id, None, None)
            else:
                # At reset, SOC is the pre-interval state. Subsequent boundaries
                # report the previous settled interval, before the next standby loss.
                before = energy if step == frame.episode_start else energy * (1 - battery['loss_coefficient'])
                power_limit = battery['nominal_power'] * float(np.interp(before / battery['capacity'], *curve))
                transfer = interval.battery_terminal_kwh
                if abs(transfer) > power_limit + 1e-9:
                    storage = BatteryPrediction('outside_nominal_limits', version_id, None, None)
                elif operational_model:
                    storage = twin.predict_battery(before, transfer, decision_step=step, version_id=version_id)
                else:
                    storage = battery_transfer(battery, before, transfer, version_id=version_id)
                energy = storage.energy_after_kwh
                battery_status = 'blocked_after_invalid_transfer'
            output.append(RolloutStep(step, thermal, storage))
            history = {key: value for key, value in history.items() if value.step >= step - frame.thermal_lookback}
        return tuple(output)

    return RolloutResult(frame.episode_id, digest(frame), digest(plan),
                         digest(frame.forecast) if frame.forecast is not None else None,
                         evaluate(reference, reference.model_id, operational_model=False),
                         evaluate(operational, frame.operational.version_id, operational_model=True))
