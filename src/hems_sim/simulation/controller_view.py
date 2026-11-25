"""Build the permitted development payload from a single decision cutoff."""

from dataclasses import dataclass
from math import isfinite

from .benchmark_records import PUBLIC_OBSERVATIONS, observation_view
from .forecast_error import CHANNELS


@dataclass(frozen=True)
class ViewPolicy:
    history_steps: int
    omitted: tuple[str, ...] = ()
    delayed: tuple[str, ...] = ()
    delay_steps: int = 0

    def __post_init__(self):
        if (type(self.history_steps) is not int or self.history_steps < 1
                or type(self.delay_steps) is not int or self.delay_steps < 0):
            raise ValueError('Invalid history length or delay')
        if not set(self.omitted + self.delayed) <= set(PUBLIC_OBSERVATIONS):
            raise ValueError('Unsupported observation channel')


def controller_view(step, names, observations, forecasts, policy):
    """Project bounded observation history and the latest issued forecast."""
    delayed = set(policy.delayed) - set(policy.omitted) if policy.delay_steps else set()
    immediate_mask = tuple(set(policy.omitted) | delayed)
    delayed_mask = tuple(set(PUBLIC_OBSERVATIONS) - delayed)
    history = []
    for at in range(step - policy.history_steps + 1, step + 1):
        fields = {}
        for source, mask in ((at, immediate_mask), (at - policy.delay_steps, delayed_mask)):
            if len(mask) < len(PUBLIC_OBSERVATIONS) and source in observations:
                visible = observation_view(names, observations[source], missing=mask)
                fields.update({name: {'value': value, 'source_step': source} for name, value in visible.items()})
        if fields:
            history.append({'step': at, 'fields': {name: fields[name] for name in PUBLIC_OBSERVATIONS if name in fields}})
    available = [(issue['issue_step'], issue) for issue in forecasts if issue['issue_step'] <= step]
    forecast = None
    if available:
        issued, issue = max(available, key=lambda pair: pair[0])
        rows = []
        for row in issue['rows']:
            if not row['source_step'] < issued < row['target_step']:
                raise ValueError('Invalid forecast timing')
            if row['target_step'] <= step:
                continue
            values = {name: float(row['values'][name]) for name in CHANNELS}
            if not all(isfinite(value) for value in values.values()):
                raise ValueError('Nonfinite forecast value')
            rows.append({'target_step': row['target_step'], 'values': values})
        forecast = {'issue_step': issued, 'rows': rows}
    return {'decision_step': step, 'history': history, 'forecast': forecast}
