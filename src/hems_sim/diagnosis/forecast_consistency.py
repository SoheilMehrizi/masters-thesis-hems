"""Check a declared fixture forecast against its public input at issue time."""

from dataclasses import dataclass
from math import isclose

from hems_sim.simulation.forecast_error import forecast_source_step
from hems_sim.twins.synchronization import OUTDOOR


FIXTURE_RULE = 'online-forecast-daily-lag-v1'


@dataclass(frozen=True)
class ForecastConsistency:
    status: str
    source_step: int | None = None
    available_at: int | None = None
    offset_c: float | None = None


def check_outdoor_forecast(frame, target, *, declared_rule):
    if declared_rule != FIXTURE_RULE:
        return ForecastConsistency('unsupported_rule')
    forecast = frame.forecast
    if forecast is None or forecast.issue_step != frame.decision_step:
        return ForecastConsistency('missing_issued_forecast')
    values = next((values for step, values in forecast.rows if step == target), None)
    if values is None:
        return ForecastConsistency('missing_issued_forecast')
    source = forecast_source_step(frame.episode_start, forecast.issue_step, target)
    readings = [reading for reading in frame.history if reading.channel == OUTDOOR
                and reading.source_step == source and reading.available_at <= forecast.issue_step]
    if not readings:
        return ForecastConsistency('missing_public_source', source)
    reading = max(readings, key=lambda item: item.available_at)
    offset = dict(values)['outdoor_temperature_c'] - reading.value
    status = 'consistent' if isclose(offset, 0.0, rel_tol=0, abs_tol=1e-6) else 'inconsistent'
    return ForecastConsistency(status, source, reading.available_at, offset)
