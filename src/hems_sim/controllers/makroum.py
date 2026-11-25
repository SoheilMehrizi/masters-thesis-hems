"""El Makroum-style orchestration for the shared hourly EV scheduling fixture."""

import json
from dataclasses import dataclass
from math import ceil
from time import monotonic

from .direct_llm import Decision, ProviderError, unique_fields
from .mpc import Dispatch, Plan, initial_conflict
from .mpc_validation import TOLERANCE, first_command, predict_interval


METHOD_ID = 'el-makroum-adapted-ev-v1'
ORCHESTRATOR = """You orchestrate an EV charging request. Choose one of allowed_actions.
Return only {"action":"<action>"}. Inspect prices and the confirmed EV contract, delegate to the specialist,
commit its returned window and finish. Use abstain when no valid window can be committed."""
SPECIALIST = """Use the supplied eligible contiguous charging windows. Choose the window with the lowest
tariff_cost, breaking ties by earliest start. Return only {"start":<integer start step>}."""


@dataclass(frozen=True)
class Window:
    start: int
    powers_kw: tuple[float, ...]
    tariff_cost: float
    preference_version: int
    deadline: int
    target_kwh: float

    def offer(self):
        return dict(start=self.start, powers_kw=self.powers_kw, tariff_cost=self.tariff_cost)


def available_windows(request):
    """Enumerate deadline-valid contiguous windows, with a partial final hour."""
    model = request.model
    need = (request.ev_target_kwh - request.ev_energy_kwh) / model.ev_efficiency
    duration = ceil(max(0.0, need - TOLERANCE) / model.ev_kw)
    if not duration:
        return ()
    powers = (model.ev_kw,) * (duration - 1) + (min(model.ev_kw, need - (duration - 1) * model.ev_kw),)
    windows = []
    for index in range(len(request.intervals) - duration + 1):
        rows = request.intervals[index:index + duration]
        if rows[-1].step < request.ev_deadline and all(row.ev_connected for row in rows):
            cost = sum(row.import_price * power for row, power in zip(rows, powers, strict=True))
            windows.append(Window(rows[0].step, powers, cost, request.preference_version,
                                  request.ev_deadline, request.ev_target_kwh))
    return tuple(windows)


def _decision(request, status, detail=''):
    plan = Plan(status, request, detail=detail)
    commands, reason = first_command(request, plan)
    return Decision(plan, commands, reason)


def validate_window(request, window):
    """Recheck retained commitments against the new measured boundary."""
    if request.ev_deadline is None or any(row.hvac_allowed or row.battery_allowed for row in request.intervals):
        return _decision(request, 'unsupported', 'Expected an EV-only confirmed deadline')
    if window is not None and (window.preference_version, window.deadline, window.target_kwh) != (
            request.preference_version, request.ev_deadline, request.ev_target_kwh):
        return _decision(request, 'stale_window', 'Confirmed EV contract changed')
    powers = {} if window is None else dict(enumerate(window.powers_kw, start=window.start))
    model = request.model
    state = (request.temperature_c, request.battery_energy_kwh, request.ev_energy_kwh)
    cost = 0.0
    rows = []
    for interval in request.intervals:
        power = powers.get(interval.step, 0.0)
        net, state = predict_interval(model, interval, state, 0.0, 0.0, 0.0, 0.0, power)
        imported, exported = max(net, 0.0), max(-net, 0.0)
        cost += imported * interval.import_price - exported * interval.export_price
        rows.append(Dispatch(interval.step, 0.0, 0.0, 0.0, 0.0, power, imported, exported, *state))
    plan = Plan('proposed', request, tuple(rows), cost)
    commands, reason = first_command(request, plan)
    if reason:
        plan = Plan('rejected', request, plan.rows, plan.cost, reason)
    return Decision(plan, commands, reason)


def orchestrate(request, provider):
    """Return the decision, its retained window and a typed tool-action log."""
    conflict = initial_conflict(request)
    if conflict:
        return _decision(request, 'current_violation', conflict), None, ()
    if request.ev_deadline is None or any(row.hvac_allowed or row.battery_allowed for row in request.intervals):
        return _decision(request, 'unsupported', 'Expected an EV-only confirmed deadline'), None, ()
    if request.ev_deadline > request.step + len(request.intervals):
        return _decision(request, 'needs_lookahead', 'Forecast does not reach deadline'), None, ()
    if request.ev_target_kwh - request.ev_energy_kwh <= TOLERANCE:
        return validate_window(request, None), None, ()

    started = monotonic()
    events = []
    model_name = None
    usage = [[], []]

    def call(prompt, message):
        nonlocal model_name
        reply = provider(prompt, json.dumps(message, allow_nan=False))
        model_name = reply.model
        usage[0].append(reply.input_tokens)
        usage[1].append(reply.output_tokens)
        if not isinstance(reply.content, str) or len(reply.content) > 8192:
            raise ValueError('Invalid agent reply size')
        value = json.loads(reply.content, object_pairs_hook=unique_fields)
        if not isinstance(value, dict):
            raise ValueError('Expected an agent JSON object')
        return value

    def finish(decision, selection=None):
        tokens = [sum(values) if values and all(type(v) is int and v >= 0 for v in values) else None
                  for values in usage]
        return (Decision(decision.plan, decision.commands, decision.fallback_reason,
                         monotonic() - started, model_name, *tokens), selection, tuple(events))

    context, selected = {}, None
    try:
        # Two data tools (in either order), delegation, commit, finish.
        for _ in range(5):
            pending = [name for name in ('get_prices', 'get_contract') if name not in context]
            if not pending:
                pending = (['delegate'] if selected is None else
                           ['commit'] if 'committed' not in context else ['finish'])
            allowed = [*pending, 'abstain']
            reply = call(ORCHESTRATOR, dict(request='Schedule the confirmed EV target before departure.',
                                            context=context, allowed_actions=allowed))
            if set(reply) != {'action'} or reply['action'] not in allowed:
                raise ValueError('Invalid or out-of-order orchestrator action')
            action = reply['action']
            events.append(action)
            if action == 'get_prices':
                context[action] = [{'step': row.step, 'price': row.import_price} for row in request.intervals]
            elif action == 'get_contract':
                context[action] = dict(preference_version=request.preference_version, deadline=request.ev_deadline,
                                       target_kwh=request.ev_target_kwh, current_kwh=request.ev_energy_kwh)
            elif action == 'delegate':
                windows = available_windows(request)
                events.append('price_windows')
                if not windows:
                    return finish(_decision(request, 'infeasible', 'No eligible contiguous charging window'))
                reply = call(SPECIALIST, dict(contract=context['get_contract'], windows=[w.offer() for w in windows]))
                events.append('ev_specialist')
                if set(reply) != {'start'} or type(reply['start']) is not int:
                    raise ValueError('Invalid specialist selection')
                selected = next((item for item in windows if item.start == reply['start']), None)
                if selected is None:
                    raise ValueError('Specialist selected an ineligible window')
                context['recommended_window'] = selected.offer()
            elif action == 'commit':
                decision = validate_window(request, selected)
                if decision.fallback_reason:
                    return finish(decision)
                context['committed'] = True
            elif action == 'finish':
                return finish(decision, selected)
            else:
                return finish(_decision(request, 'abstained', 'Orchestrator abstained'))
    except ProviderError as error:
        return finish(_decision(request, 'provider_failure', str(error)))
    except (ValueError, TypeError, RecursionError):
        return finish(_decision(request, 'invalid_output', 'Invalid agent action or response'))
    return finish(_decision(request, 'iteration_limit', 'Orchestrator did not finish'))
