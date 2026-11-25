"""Replay the same public EV fixture across coordination topologies."""

import json
from dataclasses import asdict

from hems_sim.controllers.agent_workflow import CandidateSet, Snapshot, coordinate, usage_summary
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.intervention import authorize_dispatch
from hems_sim.controllers.mpc import Interval, Model, Request, solve
from hems_sim.controllers.rule_based import CHARGER


def replay(topology, *, failure='none', call_budget=5):
    """Run deterministic test providers, then independently validate a schedule."""
    snapshot = Snapshot(17, 1, (('connected_electric_vehicle_at_charger_audit_charger_soc', .3),),
                        ('fixture:public-ev-state:17',))
    candidates = CandidateSet(('diagnose', 'fallback'), ('query_belief', 'abstain'), ('charge', 'defer'))
    requested = {'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'charge'}

    def provider(role):
        def respond(_prompt, payload):
            request = json.loads(payload)
            point = request['point']
            if failure == 'timeout' and point == 'D2':
                raise TimeoutError
            if failure == 'malformed' and point == 'D5':
                return ModelReply('not JSON', 'scripted')
            choice = 'defer' if failure == 'disagree' and role == 'intervention' else requested[point]
            return ModelReply(json.dumps(dict(request_id=request['request_id'], choice=choice)), 'scripted')
        return respond

    providers = {role: provider(role) for role in ('coordinator', 'diagnosis', 'intervention')}
    decision = coordinate(topology, snapshot, candidates, providers, call_budget=call_budget)
    usage = usage_summary(decision, call_budget=call_budget)
    result = dict(mode='scripted_fixed_evidence', coordination=asdict(decision),
                  topology=topology.value, test_condition=failure, snapshot=asdict(snapshot),
                  offered_candidates=asdict(candidates), usage=usage,
                  validation='no_schedule', simulated_commands=None, observed_recovery=None)
    if decision.proposal_id == 'charge':
        model = Model('fixed-evidence-ev-v1', .9, 1, 1, 3, 3, 2, 8, .9, .9, 7.2, 40, .85)
        interval = Interval(17, 23, 0, 0, .2, hvac_allowed=False, battery_allowed=False, ev_connected=True)
        request = Request(17, 1, 'fixture', 17, model, 23, 0, 12, (interval,), (None, None), 18, 12.5)
        allowed = frozenset() if failure == 'revoked' else frozenset({CHARGER})
        commands, reason = authorize_dispatch(request, solve(request), allowed_actions=allowed)
        result.update(validation=reason or 'validated_proposal', simulated_commands=commands if not reason else None)
    return result
