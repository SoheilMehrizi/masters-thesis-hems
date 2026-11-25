"""Constrained direct LLM scheduling with a deterministic execution gate."""

import hashlib
import json
from dataclasses import asdict, dataclass
from math import isfinite
from time import monotonic

from .mpc import Dispatch, Plan, initial_conflict
from .mpc_validation import first_command, predict_interval


METHOD_ID = 'direct-llm-v1'
PROMPT_VERSION = 'direct-schedule-v3'
POWER_FIELDS = ('heating_kw', 'cooling_kw', 'charge_kw', 'discharge_kw', 'ev_kw')
SYSTEM_PROMPT = """Propose a feasible household schedule using only the supplied request.
Choose electrical powers in kW for the provided one-hour intervals. Prefer lower import charges
minus explicit export credit, but submit a feasible schedule even if you cannot prove it is cheapest.
Set heating and cooling to zero when hvac_allowed is false. Set both battery powers to zero
when battery_allowed is false. Set EV power to zero when ev_connected is false or step >= ev_deadline.
Inactive devices do not prevent scheduling the other devices.
Use grid net power = fixed load - PV + heating + cooling + battery charge - battery discharge + EV charge.
Next indoor temperature = retention * indoor + (1 - retention) * outdoor
+ heating_c_per_kwh * heating - cooling_c_per_kwh * cooling.
Next battery energy = battery + battery_charge_efficiency * charge - discharge / battery_discharge_efficiency.
Next EV energy = EV energy + ev_efficiency * EV charge. Before the deadline, allocate any positive gap
between ev_target_kwh and ev_energy_kwh across the connected intervals within the ev_kw limit.
The action at step t advances the state to step t+1. A deadline immediately after the last listed
interval is valid and is checked after that last action. Do not add a row for the deadline.
The first comfort entry applies to the initial temperature. Each following entry applies after one action.
Null comfort entries mean no active band. Stay within all nominal power and energy limits.
Before emitting JSON, compute the next temperature for each row and compare it with that row's ending band.
If first_interval_thermal_check is supplied, compare its passive temperature with its ending band.
If passive temperature is below the lower bound, schedule enough heating in that first row to close the gap.
If it exceeds the upper bound, schedule enough cooling. EV charging cannot offset a comfort violation.
Carry the resulting indoor temperature into the next interval and check its ending band too.
Never use opposing HVAC or battery modes simultaneously.
Return only one JSON object with keys request_id and schedule. Copy the supplied request_id.
Provide one row per listed interval in order with exactly step, heating_kw, cooling_kw,
charge_kw, discharge_kw, and ev_kw. Use nonnegative numbers and explicit zeroes for unused devices.
Only return null for schedule if you cannot construct a feasible candidate from the supplied inputs.
Do not revise the confirmed requirements."""


class ProviderError(Exception):
    """Transport or protocol failure, with no raw endpoint response included."""


class ProposalError(ValueError):
    """A fixed validation message suitable for the saved run receipt."""


@dataclass(frozen=True)
class ModelReply:
    content: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class Decision:
    plan: Plan
    commands: dict[str, float]
    fallback_reason: str
    latency_seconds: float | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('Duplicate JSON fields')
    return fields


def _proposal(request, request_id, content):
    if not isinstance(content, str) or len(content) > 1_000_000:
        raise ProposalError('Invalid model output size')
    content = content.strip()
    lines = content.splitlines()
    if len(lines) >= 3 and lines[0].lower() in ('```json', '```') and lines[-1] == '```':
        content = '\n'.join(lines[1:-1])
    try:
        data = json.loads(content, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise ProposalError('Expected valid JSON with unique fields') from None
    if not isinstance(data, dict) or set(data) != {'request_id', 'schedule'}:
        raise ProposalError('Expected exactly request_id and schedule')
    if data['request_id'] != request_id:
        raise ProposalError('Response request ID did not match')
    schedule = data['schedule']
    if schedule is None:
        return Plan('abstained', request, detail='Model did not propose a schedule')
    if not isinstance(schedule, list) or len(schedule) != len(request.intervals):
        raise ProposalError('Expected a schedule row for every interval')
    model = request.model
    state = (request.temperature_c, request.battery_energy_kwh, request.ev_energy_kwh)
    cost = 0.0
    rows = []
    for interval, row in zip(request.intervals, schedule, strict=True):
        if (not isinstance(row, dict) or set(row) != {'step', *POWER_FIELDS}
                or type(row['step']) is not int or row['step'] != interval.step):
            raise ProposalError('Schedule row had the wrong interval or fields')
        power = tuple(row[name] for name in POWER_FIELDS)
        if not all(type(value) in (int, float) and isfinite(value) and value >= 0 for value in power):
            raise ProposalError('Expected finite nonnegative powers')
        net, state = predict_interval(model, interval, state, *power)
        imported, exported = max(net, 0.0), max(-net, 0.0)
        cost += imported * interval.import_price - exported * interval.export_price
        if not all(isfinite(value) for value in (net, *state, cost)):
            raise ProposalError('Nonfinite state or cost from proposed powers')
        rows.append(Dispatch(interval.step, *power, imported, exported, *state))
    return Plan('proposed', request, tuple(rows), cost)


def schedule(request, provider):
    """Call the model once and apply the same validator as the optimizer baseline."""
    conflict = initial_conflict(request)
    if conflict or (request.ev_deadline is not None and request.ev_deadline > request.step + len(request.intervals)):
        plan = (Plan('current_violation', request, detail=conflict) if conflict
                else Plan('needs_lookahead', request, detail='The supplied horizon ends before the EV deadline'))
        commands, reason = first_command(request, plan)
        return Decision(plan, commands, reason)

    payload = asdict(request)
    serialized = json.dumps(payload, sort_keys=True, allow_nan=False)
    request_id = hashlib.sha256(serialized.encode()).hexdigest()[:16]
    message = {'request_id': request_id, 'request': payload}
    first_band = request.comfort[1]
    if request.intervals[0].hvac_allowed and first_band is not None:
        _, (passive_c, _, _) = predict_interval(
            request.model, request.intervals[0],
            (request.temperature_c, request.battery_energy_kwh, request.ev_energy_kwh), 0, 0, 0, 0, 0)
        if isfinite(passive_c):
            message['first_interval_thermal_check'] = {
                'passive_temperature_c': passive_c, 'ending_band_c': first_band,
            }
    started = monotonic()
    reply = None
    try:
        reply = provider(SYSTEM_PROMPT, json.dumps(message, allow_nan=False))
    except ProviderError as error:
        plan = Plan('provider_failure', request, detail=str(error))
    else:
        try:
            plan = _proposal(request, request_id, reply.content)
        except ProposalError as error:
            plan = Plan('invalid_output', request, detail=str(error))
        except (ValueError, OverflowError, RecursionError):
            plan = Plan('invalid_output', request, detail='Schedule contains values outside the accepted numeric range')
    elapsed = monotonic() - started
    commands, reason = first_command(request, plan)
    if plan.status == 'proposed':
        plan = (Plan('rejected', request, plan.rows, plan.cost, reason) if reason else plan)
    return Decision(plan, commands, reason, elapsed, reply.model if reply else None,
                    reply.input_tokens if reply else None, reply.output_tokens if reply else None)
