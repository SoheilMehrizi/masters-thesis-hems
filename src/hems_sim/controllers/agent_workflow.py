"""Shared fixed-evidence coordination contracts for simulator development."""

from dataclasses import asdict, dataclass
from enum import Enum
from hashlib import sha256
import json
from math import isfinite
from time import monotonic

from hems_sim.simulation.benchmark_records import PUBLIC_OBSERVATIONS

from .model_protocol import ProviderError, unique_fields


CONTRACT_VERSION = 'hems-agent-contract-v1'
# D1 prompt revision approved 2026-12-03: D1 offers two explicit routes, each
# described to the model, so an abstention means only "unsure" (P8 protocol).
WORKFLOW_PROMPT_VERSION = 'd1-explicit-routes-v2'
KEEP_SCHEDULE = 'keep_current_schedule'
CHOICE_DESCRIPTIONS = {
    'D1': {
        'replan': ('Replan this hour: use the diagnosis and the Twin-ranked candidate schedules, '
                   'then choose one of them at decision D5.'),
        KEEP_SCHEDULE: ('Do not replan this hour: dispatch the validated deterministic fallback '
                        '(comfort-first HVAC, charge the EV if below target, battery idle). '
                        'Appropriate when nothing has changed that a new plan could improve.'),
        # Offered only when D2 is enabled in the home loop (decision 2026-12-04).
        'diagnose': ('Check the causal diagnosis first (decision D2), then replan from the Twin-ranked '
                     'candidates only if the diagnosis supports a cause; otherwise the hour uses the '
                     'deterministic fallback.'),
    },
    'D2': {
        'query_belief': ('Use the current causal diagnosis (status, causes and probabilities in the snapshot). '
                         'Replanning continues only if it names a supported cause or confirms a healthy home.'),
        'abstain': 'Do not rely on the diagnosis this hour; the hour uses the deterministic fallback.',
    },
}


# D2 abstention policy (fix 2026-12-06, opt-in). Under 'fallback' (the original contract) an unusable
# diagnosis -- D2 'abstain', or a queried diagnosis that abstains or reports an unknown cause -- sends
# the hour to the deterministic fallback, which in noisy or mismatched homes blocks recovery for hours
# (ablation: twin_mismatch 0.071 vs 1.000 without D2). Under 'replan' the hour replans WITHOUT relying
# on the diagnosis: D5 still chooses among the Twin-ranked candidates, which the runtime ranks by
# worst case when the diagnosis is uncertain, exactly as when D2 is not consulted.
D2_ABSTENTION_POLICIES = ('fallback', 'replan')
D2_REPLAN_DESCRIPTIONS = {
    'D1': dict(CHOICE_DESCRIPTIONS['D1'], diagnose=(
        'Check the causal diagnosis first (decision D2), then replan from the Twin-ranked candidates; if the '
        'diagnosis is not usable, the candidates are ranked without relying on it.')),
    'D2': dict(CHOICE_DESCRIPTIONS['D2'],
               query_belief=('Use the current causal diagnosis (status, causes and probabilities in the snapshot). '
                             'If it names no supported cause, replanning continues without relying on it.'),
               abstain='Do not rely on the diagnosis this hour; replan from candidates ranked without it.'),
}


class Topology(str, Enum):
    CENTRALIZED = 'centralized'
    HIERARCHICAL = 'hierarchical'
    DECENTRALIZED = 'decentralized'


ROLE_TOOLS = {
    'coordinator': ('D1', 'D2', 'D5'),
    'diagnosis': ('D2',),
    'intervention': ('D5',),
}


@dataclass(frozen=True)
class Snapshot:
    decision_step: int
    preference_version: int
    readings: tuple[tuple[str, float], ...]
    evidence_ids: tuple[str, ...]

    def __post_init__(self):
        if (type(self.decision_step) is not int or self.decision_step < 0
                or type(self.preference_version) is not int or self.preference_version < 1
                or not isinstance(self.readings, tuple) or not isinstance(self.evidence_ids, tuple)
                or len(dict(self.readings)) != len(self.readings)
                or any(name not in PUBLIC_OBSERVATIONS or type(value) not in (int, float) or not isfinite(value)
                       for name, value in self.readings)
                or not all(isinstance(item, str) and item for item in self.evidence_ids)
                or len(set(self.evidence_ids)) != len(self.evidence_ids)):
            raise ValueError('Invalid public snapshot')


@dataclass(frozen=True)
class CandidateSet:
    route: tuple[str, ...]
    diagnostic_tool: tuple[str, ...]
    intervention: tuple[str, ...]

    def for_point(self, point):
        return {'D1': self.route, 'D2': self.diagnostic_tool, 'D5': self.intervention}[point]

    def __post_init__(self):
        allowed = {
            'route': {'diagnose', 'replan', 'clarify', 'fallback', KEEP_SCHEDULE},
            'diagnostic_tool': {'read_residuals', 'query_belief', 'inspect_twin', 'abstain'},
        }
        for name, values in (('route', self.route), ('diagnostic_tool', self.diagnostic_tool),
                             ('intervention', self.intervention)):
            if (not isinstance(values, tuple) or not all(isinstance(value, str) and value for value in values)
                    or len(set(values)) != len(values) or (name in allowed and not set(values) <= allowed[name])):
                raise ValueError('Invalid candidate IDs for decision point')


@dataclass(frozen=True)
class Event:
    point: str
    role: str
    status: str
    request_id: str
    choice: str | None
    elapsed_seconds: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    eligible_choices: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    # Live-pilot diagnostics (2026-12-02): fence flag, exception class and, for
    # invalid replies only, a bounded excerpt. Excerpts are kept only for the
    # model's own reply text; request headers and credentials never enter it.
    reply_fenced: bool = False
    error_type: str | None = None
    error_detail: str | None = None
    reply_excerpt: str | None = None


@dataclass(frozen=True)
class Coordination:
    status: str
    reason: str
    proposal_id: str | None
    events: tuple[Event, ...]


def usage_summary(decision, *, call_budget, diagnostic_calls=0, twin_calls=0, solver_seconds=None,
                  provider_cost=None, delivery_retries=0, training_seconds=None):
    """Use null for unavailable accounting values and zero for measured absence."""
    events = decision.events

    def tokens(name):
        values = tuple(getattr(event, name) for event in events)
        return sum(values) if all(value is not None for value in values) else None

    return dict(schema='hems-usage-v1', call_budget=call_budget, model_calls=len(events),
                elapsed_provider_seconds=sum(event.elapsed_seconds for event in events),
                input_tokens=tokens('input_tokens'), output_tokens=tokens('output_tokens'),
                diagnostic_calls=diagnostic_calls, twin_calls=twin_calls,
                solver_calls=int(solver_seconds is not None), solver_seconds=solver_seconds,
                provider_cost=provider_cost, delivery_retries=delivery_retries, training_seconds=training_seconds)


def _consult(provider, snapshot, choices, point, role, diagnostic=None, descriptions_table=None):
    if point not in ROLE_TOOLS[role]:
        raise ValueError('Role cannot make this decision')
    body = dict(version=CONTRACT_VERSION, snapshot=asdict(snapshot), point=point, choices=choices)
    table = descriptions_table or CHOICE_DESCRIPTIONS
    descriptions = {c: table[point][c] for c in choices if c in table.get(point, {})}
    if descriptions:
        body['choice_descriptions'] = descriptions
    if diagnostic is not None:
        body['diagnosis'] = asdict(diagnostic)
    request_id = sha256(json.dumps(body, sort_keys=True, allow_nan=False).encode()).hexdigest()
    prompt = (f'Role: {role}. Decision: {point}. Use only the public snapshot. '
              'Return JSON with exactly request_id and choice. Copy the request ID. '
              'Select an offered choice or return null. The independent validator controls dispatch.')
    if descriptions:
        prompt += (' Each offered choice is described in choice_descriptions; choose the one that fits the '
                   'snapshot. Return null only if you cannot decide (the hour then uses the deterministic fallback).')
    started = monotonic()
    reply = None
    choice = None
    fenced, error_type, error_detail, excerpt = False, None, None, None
    try:
        reply = provider(prompt, json.dumps(dict(body, request_id=request_id), allow_nan=False))
        if not isinstance(reply.content, str) or len(reply.content) > 8192:
            raise ValueError('Invalid response size')
        content = reply.content.strip()
        lines = content.splitlines()
        # Live models often wrap JSON in one Markdown fence; accept exactly that form.
        if len(lines) >= 3 and lines[0].strip().lower() in ('```json', '```') and lines[-1].strip() == '```':
            fenced = True
            content = '\n'.join(lines[1:-1])
        output = json.loads(content, object_pairs_hook=unique_fields)
        if (not isinstance(output, dict) or set(output) != {'request_id', 'choice'}
                or output['request_id'] != request_id
                or (output['choice'] is not None and output['choice'] not in choices)):
            raise ValueError('Invalid response contract')
        choice = output['choice']
        status = 'chosen' if choice is not None else 'abstained'
    except (ProviderError, TimeoutError) as error:
        status, error_type = 'provider_unavailable', type(error).__name__
        error_detail = str(error)[:200]
    except (ValueError, TypeError, AttributeError, RecursionError) as error:
        status, error_type = 'invalid_output', type(error).__name__
        error_detail = str(error)[:200]
        text = getattr(reply, 'content', None)
        if isinstance(text, str):
            excerpt = text[:300]
    usage = (getattr(reply, 'input_tokens', None), getattr(reply, 'output_tokens', None))
    safe_usage = tuple(value if type(value) is int and value >= 0 else None for value in usage)
    return Event(point, role, status, request_id, choice, monotonic() - started, *safe_usage,
                 eligible_choices=choices, evidence_ids=snapshot.evidence_ids, reply_fenced=fenced,
                 error_type=error_type, error_detail=error_detail, reply_excerpt=excerpt)


def coordinate(topology, snapshot, candidates, providers, *, call_budget, diagnostic_tool=None,
               d2_abstention='fallback'):
    """Propose an offered intervention against fixed evidence with bounded calls."""
    if not isinstance(topology, Topology) or type(call_budget) is not int or call_budget < 0:
        raise ValueError('Invalid coordination topology or call budget')
    if d2_abstention not in D2_ABSTENTION_POLICIES:
        raise ValueError('Invalid D2 abstention policy')
    table = D2_REPLAN_DESCRIPTIONS if d2_abstention == 'replan' else None
    events = []
    route = None
    diagnostic = None

    def finish(status, reason, proposal=None):
        return Coordination(status, reason, proposal, tuple(events))

    for point, specialist in (('D1', 'coordinator'), ('D2', 'diagnosis'), ('D5', 'intervention')):
        if point == 'D2' and route == 'replan':
            continue
        choices = candidates.for_point(point)
        if not choices:
            return finish('fallback', 'no_eligible_choices')
        roles = ('coordinator',)
        if topology is Topology.HIERARCHICAL:
            roles = (specialist,)
        elif topology is Topology.DECENTRALIZED and point != 'D1':
            roles = ('coordinator', specialist)
        if len(events) + len(roles) > call_budget:
            return finish('fallback', 'call_budget_exhausted')
        choices_made = []
        for role in roles:
            if role not in providers:
                return finish('fallback', f'missing_{role}_provider')
            event = _consult(providers[role], snapshot, choices, point, role, diagnostic, table)
            events.append(event)
            if event.status != 'chosen':
                return finish('fallback', event.status)
            choices_made.append(event.choice)
        if len(set(choices_made)) != 1:
            return finish('fallback', 'peer_disagreement')
        choice = choices_made[0]
        if point == 'D1':
            route = choice
            if route in ('clarify', 'fallback'):
                return finish(route, 'selected_route')
            if route == KEEP_SCHEDULE:
                return finish('fallback', 'model_kept_schedule')
        if point == 'D2' and choice == 'abstain':
            if d2_abstention == 'fallback':
                return finish('fallback', 'diagnostic_abstention')
            continue  # replan without the diagnosis (D5 next)
        if point == 'D2' and diagnostic_tool is not None:
            from hems_sim.diagnosis.disposition import Diagnosis

            try:
                diagnostic = diagnostic_tool(choice)
            except (ValueError, OSError, TimeoutError):
                return finish('fallback', 'diagnostic_tool_failure')
            if not isinstance(diagnostic, Diagnosis) or diagnostic.step != snapshot.decision_step:
                return finish('fallback', 'invalid_diagnostic_result')
            if diagnostic.status in ('abstain', 'unknown') and d2_abstention == 'fallback':
                return finish('fallback', diagnostic.reason)
        if point == 'D5':
            return finish('proposal', 'independent_validation_required', choice)
