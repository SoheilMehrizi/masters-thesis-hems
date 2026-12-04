"""D1 two-route prompt (approved 2026-12-03): explicit routes, described choices."""

import json
import unittest

from hems_sim.controllers.agent_workflow import (
    CHOICE_DESCRIPTIONS, KEEP_SCHEDULE, CandidateSet, Snapshot, Topology, coordinate)
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.evaluation.diagnostic_metrics import gate_interventions


SNAPSHOT = Snapshot(20, 1, (('hour', 20),), ('evidence',))
CANDIDATES = CandidateSet(('replan', KEEP_SCHEDULE), (), ('a', 'b'))


def provider(d1_choice, seen=None):
    def reply(prompt, message):
        body = json.loads(message)
        if seen is not None:
            seen.append((prompt, body))
        choice = d1_choice if body['point'] == 'D1' else 'b'
        return ModelReply(json.dumps({'request_id': body['request_id'], 'choice': choice}), 'fixture')
    return reply


TWO_ROUTES = {k: CHOICE_DESCRIPTIONS['D1'][k] for k in ('replan', KEEP_SCHEDULE)}


class D1RouteTests(unittest.TestCase):
    def run_d1(self, choice, seen=None):
        roles = {role: provider(choice, seen) for role in ('coordinator', 'diagnosis', 'intervention')}
        return coordinate(Topology.CENTRALIZED, SNAPSHOT, CANDIDATES, roles, call_budget=5)

    def test_d1_payload_describes_both_routes(self):
        seen = []
        self.run_d1('replan', seen)
        prompt, body = seen[0]
        self.assertEqual(body['point'], 'D1')
        self.assertEqual(body['choices'], ['replan', KEEP_SCHEDULE])
        # Only offered routes are described, so the d1-explicit-routes-v2 payload is unchanged
        # when D2 is not enabled ('diagnose' is offered only with D2, 2026-12-04).
        self.assertEqual(body['choice_descriptions'], TWO_ROUTES)
        self.assertIn('choice_descriptions', prompt)
        # D5 payload is unchanged: no route descriptions.
        self.assertNotIn('choice_descriptions', seen[1][1])

    def test_replan_reaches_d5(self):
        result = self.run_d1('replan')
        self.assertEqual((result.status, result.proposal_id), ('proposal', 'b'))
        self.assertEqual([e.point for e in result.events], ['D1', 'D5'])

    def test_keep_schedule_is_a_model_route_not_an_abstention(self):
        result = self.run_d1(KEEP_SCHEDULE)
        self.assertEqual((result.status, result.reason, result.proposal_id),
                         ('fallback', 'model_kept_schedule', None))
        self.assertEqual(result.events[0].status, 'chosen')
        abstain = self.run_d1(None)
        self.assertEqual((abstain.reason, abstain.events[0].status), ('abstained', 'abstained'))

    def test_jev_criteria_use_route_descriptions(self):
        body = dict(choices=['replan', KEEP_SCHEDULE], choice_descriptions=TWO_ROUTES, snapshot=None)
        self.assertEqual(JevEndpoint.criteria(body), TWO_ROUTES)

    def test_consultation_fallbacks_are_not_gate_interventions(self):
        decisions = [dict(local=20, fallback='model_kept_schedule'), dict(local=21, fallback='abstained'),
                     dict(local=22, fallback='provider_unavailable'), dict(local=23, fallback='ev_shortfall')]
        self.assertEqual(gate_interventions(decisions), {'ev_shortfall': 1})


if __name__ == '__main__':
    unittest.main()
