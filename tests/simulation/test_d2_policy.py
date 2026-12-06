"""D2 abstention policy (fix 2026-12-06): 'replan' continues to D5 without the diagnosis; 'fallback' unchanged."""
import json
import unittest

from hems_sim.controllers.agent_workflow import KEEP_SCHEDULE, CandidateSet, Topology, coordinate
from tests.simulation.test_fixes_20261204 import SNAPSHOT, scripted, tool


class D2PolicyTest(unittest.TestCase):
    candidates = CandidateSet(('diagnose', 'replan', KEEP_SCHEDULE), ('query_belief', 'abstain'), ('a', 'b'))

    def run_with(self, choices, status='hypothesis', policy='replan'):
        seen = []

        def provider(prompt, body):
            seen.append(json.loads(body))
            return scripted(choices)(prompt, body)
        providers = {role: provider for role in ('coordinator', 'diagnosis', 'intervention')}
        return coordinate(Topology.HIERARCHICAL, SNAPSHOT, self.candidates, providers, call_budget=6,
                          diagnostic_tool=tool(status), d2_abstention=policy), seen

    def test_abstaining_diagnosis_replans(self):
        result, _ = self.run_with({'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'b'}, status='abstain')
        self.assertEqual((result.status, result.proposal_id), ('proposal', 'b'))

    def test_unknown_diagnosis_replans(self):
        result, _ = self.run_with({'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'a'}, status='unknown')
        self.assertEqual((result.status, result.proposal_id), ('proposal', 'a'))

    def test_d2_abstention_replans_without_querying(self):
        calls = []
        providers = {role: scripted({'D1': 'diagnose', 'D2': 'abstain', 'D5': 'b'})
                     for role in ('coordinator', 'diagnosis', 'intervention')}
        result = coordinate(Topology.HIERARCHICAL, SNAPSHOT, self.candidates, providers, call_budget=6,
                            diagnostic_tool=lambda choice: calls.append(choice), d2_abstention='replan')
        self.assertEqual((result.status, result.proposal_id), ('proposal', 'b'))
        self.assertEqual(calls, [])  # the diagnosis is not queried after an abstention

    def test_descriptions_match_the_policy(self):
        _, seen = self.run_with({'D1': 'diagnose', 'D2': 'abstain', 'D5': 'b'})
        d2 = next(body for body in seen if body['point'] == 'D2')
        self.assertIn('replan', d2['choice_descriptions']['abstain'])
        _, seen = self.run_with({'D1': 'diagnose', 'D2': 'abstain', 'D5': 'b'}, policy='fallback')
        d2 = next(body for body in seen if body['point'] == 'D2')
        self.assertIn('fallback', d2['choice_descriptions']['abstain'])

    def test_original_policy_unchanged(self):
        result, _ = self.run_with({'D1': 'diagnose', 'D2': 'abstain', 'D5': 'b'}, policy='fallback')
        self.assertEqual((result.status, result.reason), ('fallback', 'diagnostic_abstention'))

    def test_invalid_policy_rejected(self):
        with self.assertRaises(ValueError):
            self.run_with({'D1': 'replan', 'D5': 'a'}, policy='ignore')


if __name__ == '__main__':
    unittest.main()
