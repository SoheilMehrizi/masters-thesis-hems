"""Closed-loop direct LLM scheduling for the whole home (P8.7, 2026-12-06).

The comparison arm for "LLM-orchestrated optimisation" (the full workflow, where the model
chooses among Twin-ranked optimizer candidates). Here the model receives the same typed
information the orchestrated model can see - measured state, contract, prices, PV/load
forecasts, device authority and limits, the SCM's public diagnosis - plus the nominal Twin's
predicted one-hour response to a grid of HVAC commands, and it chooses the normalized HVAC,
battery and EV commands itself. No optimizer generates, ranks or repairs the command.

The reply is validated here (schema, request ID, finite numbers, bounds, authority). The
runtime then applies the same independent safety gate as every method (Twin-checked physical
admission, service flagging). Invalid replies, abstentions and provider failures fall back to
the runtime's deterministic best-effort fallback and are recorded, never hidden.
"""
from dataclasses import asdict
from hashlib import sha256
import json
from math import isfinite
from time import monotonic

from .model_protocol import ModelReply, ProviderError, unique_fields

PROMPT_VERSION = 'direct-home-v1'
HVAC_GRID = (-1., -.5, -.25, 0., .25, .5, 1.)
SYSTEM_PROMPT = """You control a home energy system for the next one hour. Use only the supplied request.
Return one JSON object: {"request_id": <copy>, "hvac": h, "battery": b, "ev": e}.
Commands are normalized: hvac in [-1, 1] (positive = heating, negative = cooling, fraction of nominal HVAC power);
battery in [-1, 1] (positive = charge, negative = discharge, fraction of nominal battery power);
ev in [0, 1] (fraction of maximum EV charging power; only effective while the EV is connected).
Use 0 for any device not listed in allowed_devices.
Priorities, in order: (1) keep the indoor temperature inside the comfort band at the end of the hour;
(2) reach the EV target state of charge by its deadline; (3) lower energy cost using the price forecast.
thermal_response gives the Twin's predicted indoor temperature at the end of this hour for several hvac commands
(other devices do not change it); interpolate between them. The diagnosis says which device faults the
monitoring system currently believes are present; a reduced device capacity means the same command
does less. ev_energy_per_full_hour_kwh is the energy added by one hour at ev = 1.
Return only the JSON object. Return {"request_id": <copy>, "hvac": null, "battery": null, "ev": null}
only if you cannot propose any command."""


class DirectReplyError(ValueError):
    """A fixed validation message suitable for the run record."""


def build_request(*, opening, contract, local, transitions, prices, pv_kwh, load_kwh, outdoor_c, allowed_actions,
                  nominal, ev_capacity_kwh, thermal_response, ev_energy_per_hour_kwh, diagnosis):
    deadlines = [t - local for t in contract.ev_deadlines if t > local]
    return dict(
        hours_remaining=transitions - local,
        state=dict(indoor_temperature_c=round(opening.temperature_c, 3), outdoor_temperature_c=round(outdoor_c, 2),
                   battery_soc=round(opening.battery_soc, 4), ev_soc=round(opening.ev_soc, 4),
                   ev_connected=bool(opening.ev_connected)),
        contract=dict(comfort_band_c=[contract.comfort_low_c, contract.comfort_high_c],
                      ev_target_soc=contract.ev_target_soc, ev_deadline_in_hours=deadlines[0] if deadlines else None,
                      ev_capacity_kwh=ev_capacity_kwh),
        allowed_devices=sorted(allowed_actions),
        limits=dict(battery_capacity_kwh=nominal['stationary_battery']['capacity'],
                    battery_power_kw=nominal['stationary_battery']['nominal_power'],
                    ev_max_power_kw=nominal['ev_charger']['max_charging_power']),
        forecast=dict(price_per_kwh_next_hours=[round(p, 4) for p in prices[:12]], pv_kwh_this_hour=round(pv_kwh, 3),
                      fixed_load_kwh_this_hour=round(load_kwh, 3)),
        thermal_response=[dict(hvac=a, end_temperature_c=round(t, 3)) for a, t in thermal_response],
        ev_energy_per_full_hour_kwh=round(ev_energy_per_hour_kwh, 3),
        diagnosis=diagnosis)


def parse_reply(content, request_id, allowed_actions):
    if not isinstance(content, str) or len(content) > 100_000:
        raise DirectReplyError('invalid_output_size')
    text = content.strip()
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].lower() in ('```json', '```') and lines[-1].strip() == '```':
        text = '\n'.join(lines[1:-1])
    try:
        data = json.loads(text, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise DirectReplyError('invalid_json') from None
    if not isinstance(data, dict) or set(data) != {'request_id', 'hvac', 'battery', 'ev'}:
        raise DirectReplyError('wrong_fields')
    if data['request_id'] != request_id:
        raise DirectReplyError('request_id_mismatch')
    values = (data['hvac'], data['battery'], data['ev'])
    if all(v is None for v in values):
        return None
    if not all(type(v) in (int, float) and isfinite(v) for v in values):
        raise DirectReplyError('nonnumeric_command')
    hvac, battery, ev = (float(v) for v in values)
    if not (-1 <= hvac <= 1 and -1 <= battery <= 1 and 0 <= ev <= 1):
        raise DirectReplyError('command_out_of_bounds')
    for name, value in (('hvac', hvac), ('battery', battery), ('ev', ev)):
        if value and name not in allowed_actions:
            raise DirectReplyError('unauthorized_device:' + name)
    return hvac, battery, ev


def decide(request, provider, allowed_actions):
    """Call the model once. Returns (commands or None, event dict)."""
    body = json.dumps(request, sort_keys=True, allow_nan=False)
    request_id = sha256(body.encode()).hexdigest()[:16]
    message = json.dumps({'request_id': request_id, 'request': request}, allow_nan=False)
    started = monotonic()
    event = dict(point='direct', prompt_version=PROMPT_VERSION, request_id=request_id)
    try:
        reply = provider(SYSTEM_PROMPT, message)
    except ProviderError as error:
        event.update(status='provider_failure', detail=str(error)[:200], latency_seconds=monotonic() - started)
        return None, event
    event.update(model=reply.model, input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                 latency_seconds=monotonic() - started)
    try:
        commands = parse_reply(reply.content, request_id, allowed_actions)
    except DirectReplyError as error:
        event.update(status='invalid_output', detail=str(error))
        return None, event
    if commands is None:
        event.update(status='abstained')
        return None, event
    event.update(status='accepted', commands=dict(zip(('hvac', 'battery', 'ev'), commands)))
    return commands, event


def scripted_provider(fallback_commands):
    """Offline stand-in: proposes the deterministic best-effort command (for tests and dry runs)."""
    def provider(_system, message):
        request_id = json.loads(message)['request_id']
        hvac, battery, ev = fallback_commands
        return ModelReply(json.dumps(dict(request_id=request_id, hvac=hvac, battery=battery, ev=ev)),
                          'scripted-direct-home')
    return provider


__all__ = ['PROMPT_VERSION', 'SYSTEM_PROMPT', 'build_request', 'decide', 'parse_reply', 'scripted_provider',
           'DirectReplyError', 'asdict']
