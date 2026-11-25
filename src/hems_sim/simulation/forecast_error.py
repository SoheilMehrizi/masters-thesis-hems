"""Causal fixture forecasts from sequentially available measurements."""

from dataclasses import dataclass
from math import isfinite


CHANNELS = ('outdoor_temperature_c', 'pv_kwh', 'fixed_load_kwh')


def forecast_source_step(start, issue, target):
    """Source boundary for this fixture's daily-lag and initial persistence rule."""
    if not start < issue < target < issue + 24:
        raise ValueError('Invalid fixture forecast timing')
    return target - 24 if target - 24 >= start else issue - 1


@dataclass(frozen=True)
class ForecastBias:
    channel: str
    start: int
    end: int
    scale: float
    offset: float

    def __post_init__(self):
        if self.channel not in CHANNELS or self.start >= self.end:
            raise ValueError('Invalid forecast channel or issue window')
        if not isfinite(self.scale) or not isfinite(self.offset) or self.scale < 0:
            raise ValueError('Invalid forecast bias')


class OnlineForecast:
    """Consume the previous completed interval at each issue step."""

    def __init__(self, start, horizon, bias=None):
        if not 1 <= horizon < 24:
            raise ValueError('Horizon must be shorter than the daily lag')
        self.start = start
        self.horizon = horizon
        self.bias = bias
        self._history = []

    def issue(self, step, outdoor_temperature_c, pv_kwh, fixed_load_kwh):
        if step != self.start + len(self._history) + 1:
            raise ValueError('Expected the next sequential issue step')
        values = (outdoor_temperature_c, pv_kwh, fixed_load_kwh)
        if not all(isfinite(value) for value in values) or min(pv_kwh, fixed_load_kwh) < 0:
            raise ValueError('Invalid exogenous measurements')
        self._history.append(values)
        rows = []
        for lead in range(1, self.horizon + 1):
            target = step + lead
            source = forecast_source_step(self.start, step, target)
            forecasts = dict(zip(CHANNELS, self._history[source - self.start], strict=True))
            bias = self.bias
            if bias and bias.start <= step < bias.end:
                value = forecasts[bias.channel] * bias.scale + bias.offset
                forecasts[bias.channel] = value if bias.channel == CHANNELS[0] else max(0.0, value)
            rows.append(dict(target_step=target, source_step=source, values=forecasts))
        return dict(issue_step=step, rows=rows)
