"""Synchronize both Twins from the bounded, controller-facing observation view."""

from dataclasses import dataclass
from math import cos, isfinite, sin, tau

from hems_sim.simulation.benchmark_records import PUBLIC_OBSERVATIONS
from hems_sim.simulation.forecast_error import CHANNELS
from .reference import Evidence, INDOOR, Snapshot
from .operational import OperationalSnapshot


OUTDOOR = 'outdoor_dry_bulb_temperature'
BATTERY_SOC = 'electrical_storage_soc'
CONNECTED = 'electric_vehicle_charger_audit_charger_connected_state'
EV_SOC = 'connected_electric_vehicle_at_charger_audit_charger_soc'
UNITS = {'hour': 'dataset hour', OUTDOOR: '°C', INDOOR: '°C', BATTERY_SOC: 'fraction',
         'net_electricity_consumption': 'kWh', CONNECTED: 'flag', EV_SOC: 'fraction'}


@dataclass(frozen=True)
class Observation:
    channel: str
    source_step: int
    available_at: int
    value: float
    unit: str
    source: str = 'controller_view'


@dataclass(frozen=True)
class EnergyEstimate:
    energy_kwh: float
    nominal_capacity_kwh: float
    measured_soc: Observation
    settled_step: int | None


@dataclass(frozen=True)
class Forecast:
    issue_step: int
    rows: tuple[tuple[int, tuple[tuple[str, float], ...]], ...]


@dataclass(frozen=True)
class TwinFrame:
    decision_step: int
    history: tuple[Observation, ...]
    latest: tuple[Observation, ...]
    battery: EnergyEstimate | None
    ev: EnergyEstimate | None
    forecast: Forecast | None
    reference: Snapshot
    operational: OperationalSnapshot
    episode_id: str | None
    episode_start: int
    thermal_lookback: int
    episode_end: int


class TwinSynchronizer:
    """Keep one episode's arrival history, then issue two versioned snapshots."""

    def __init__(self, reference, operational, *, start_step, end_step, history_steps=14, episode_id=None):
        if (type(start_step) is not int or type(end_step) is not int or type(history_steps) is not int
                or not 0 <= start_step < end_step or history_steps < 1):
            raise ValueError('Invalid episode or history budget')
        if reference.model_id != operational.active_version.reference_model_id:
            raise ValueError('The Twins must share the same nominal reference')
        if episode_id is not None and (not isinstance(episode_id, str) or not episode_id.strip()):
            raise ValueError('Invalid Twin episode identity')
        self._reference = reference
        self._operational = operational
        self._start, self._end, self._history_steps = start_step, end_step, history_steps
        self._episode_id = episode_id
        ratings = reference.nominal_parameters()
        self._battery_capacity = ratings['stationary_battery']['capacity']
        self._ev_capacity = ratings['ev_battery']['capacity']
        self._records = {}
        self._step = None
        self._forecast = None

    def _parse_forecast(self, raw, cutoff):
        if raw is None:
            return None
        if set(raw) != {'issue_step', 'rows'}:
            raise ValueError('Invalid issued forecast')
        issue = raw['issue_step']
        if type(issue) is not int or not self._start <= issue <= cutoff:
            raise ValueError('Forecast unavailable at the decision step')
        rows = []
        previous = cutoff
        for row in raw['rows']:
            if set(row) != {'target_step', 'values'}:
                raise ValueError('Invalid forecast row')
            target, values = row['target_step'], row['values']
            if (type(target) is not int or target <= previous or set(values) != set(CHANNELS)
                    or not all(isfinite(value) for value in values.values())):
                raise ValueError('Invalid forecast target or values')
            rows.append((target, tuple((key, float(values[key])) for key in CHANNELS)))
            previous = target
        return Forecast(issue, tuple(rows))

    def sync(self, view, *, operational_version_id=None):
        """Consume an eligible view atomically and keep measurement/forecast provenance separate."""
        if set(view) != {'decision_step', 'history', 'forecast'}:
            raise ValueError('Expected a controller view')
        cutoff = view['decision_step']
        if (type(cutoff) is not int or not self._start <= cutoff < self._end
                or (self._step is not None and cutoff < self._step)):
            raise ValueError('Decision step outside the episode or earlier than current state')
        lower = max(self._start, cutoff - self._history_steps + 1)
        records = {key: item for key, item in self._records.items() if item.available_at >= lower}
        for row in view['history']:
            if set(row) != {'step', 'fields'}:
                raise ValueError('Invalid controller history row')
            arrival = row['step']
            if type(arrival) is not int or not self._start <= arrival <= cutoff:
                raise ValueError('History arrival outside the decision boundary')
            if arrival < lower:
                continue
            fields = row['fields']
            if set(fields) - (UNITS.keys() & set(PUBLIC_OBSERVATIONS)):
                raise ValueError('Unsupported Twin measurement channel')
            for channel, field in fields.items():
                if set(field) != {'source_step', 'value'}:
                    raise ValueError('Invalid controller measurement')
                source_step, value = field['source_step'], field['value']
                if (type(source_step) is not int or not self._start <= source_step <= arrival
                        or not isfinite(value)):
                    raise ValueError('Invalid measurement timestamp or value')
                item = Observation(channel, source_step, arrival, float(value), UNITS[channel])
                key = (channel, source_step, arrival)
                if key in records and records[key] != item:
                    raise ValueError('Conflicting Twin measurement at the same availability time')
                records[key] = item

        forecast = self._parse_forecast(view['forecast'], cutoff)
        if forecast is None or (self._forecast and self._forecast.issue_step > forecast.issue_step):
            forecast = self._forecast
        elif self._forecast and forecast.issue_step == self._forecast.issue_step:
            prior = dict(self._forecast.rows)
            for target, values in forecast.rows:
                if target in prior and prior[target] != values:
                    raise ValueError('Conflicting values for the same forecast issuance')
                prior[target] = values
            forecast = Forecast(forecast.issue_step, tuple(sorted(prior.items())))
        if forecast is not None:
            forecast = Forecast(forecast.issue_step, tuple(row for row in forecast.rows if row[0] > cutoff))
            if not forecast.rows:
                forecast = None

        latest = {}
        for item in sorted(records.values(), key=lambda item: (item.source_step, item.available_at)):
            latest[item.channel] = item
        battery = self._energy(latest.get(BATTERY_SOC), self._battery_capacity, prior_interval=True)
        connected, ev_soc = latest.get(CONNECTED), latest.get(EV_SOC)
        ev = None
        if connected and connected.value == 1.0 and ev_soc and connected.source_step == ev_soc.source_step:
            # Arrival and settled EV SOC share this channel. Preserve its
            # source boundary until the connection history can disambiguate it.
            ev = self._energy(ev_soc, self._ev_capacity, prior_interval=False)
        evidence = tuple(self._thermal(records.values()))
        reference = self._reference.snapshot(cutoff, evidence)
        operational = self._operational.snapshot(cutoff, evidence, version_id=operational_version_id)
        assert reference == operational.thermal
        self._records, self._step, self._forecast = records, cutoff, forecast
        return TwinFrame(cutoff, tuple(records[key] for key in sorted(records)),
                         tuple(latest[channel] for channel in sorted(latest)), battery, ev, forecast,
                         reference, operational, self._episode_id, self._start, self._reference.lookback, self._end)

    def _energy(self, observation, nominal_capacity, *, prior_interval):
        if observation is None or not 0 <= observation.value <= 1:
            return None
        step = observation.source_step - 1 if prior_interval and observation.source_step > self._start else None
        return EnergyEstimate(observation.value * nominal_capacity, nominal_capacity, observation, step)

    def _thermal(self, items):
        for item in items:
            if item.channel == INDOOR:
                step = item.source_step - int(item.source_step - self._start >= self._reference.lookback + 1)
                yield Evidence(INDOOR, step, item.available_at, item.value, item.source)
            elif item.channel == OUTDOOR:
                yield Evidence(OUTDOOR, item.source_step, item.available_at, item.value, item.source)
            elif item.channel == 'hour':
                if not 1 <= item.value <= 24 or not item.value.is_integer():
                    raise ValueError('Invalid dataset hour')
                angle = tau * item.value / 24
                for channel, value in (('hour_sin', sin(angle)), ('hour_cos', cos(angle))):
                    yield Evidence(channel, item.source_step, item.available_at, value, 'controller_view:hour encoding')
