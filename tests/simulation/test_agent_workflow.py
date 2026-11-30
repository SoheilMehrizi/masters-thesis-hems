"""Fixed-evidence topology and strategy validation."""

import json
import unittest

from hems_sim.controllers.agent_workflow import CandidateSet, Snapshot, Topology, coordinate
from hems_sim.controllers.decision_strategy import Gate, Mode, RankedChoice, choose, evaluate_choice
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.model_protocol import ProviderError
from hems_sim.experiments.coordination_replay import replay


class AgentWorkflowTests(unittest.TestCase):
    def test_provider_failure_is_contained(self):
        def unavailable():
            raise ProviderError('Unavailable')

        for point in ('D1', 'D2', 'D5'):
            options = dict(point=point, eligible=('hold',), llm=lambda: 'hold', replacement=unavailable,
                           gate=Gate(point, 'fixture', 'v1', .8))
            result = evaluate_choice(Mode.CASCADE, **options)
            self.assertEqual((result.choice, result.deferred, result.replacement_status),
                             ('hold', True, 'unavailable'))
            self.assertIsNone(evaluate_choice(Mode.REPLACE, **options).choice)
            self.assertIsNone(evaluate_choice(Mode.CASCADE, **(options | {'llm': unavailable})).choice)
            self.assertIsNone(evaluate_choice(Mode.LLM_ONLY, **(options | {'llm': unavailable})).choice)
        for confidence in (True, float('nan'), float('inf'), '0.8'):
            with self.assertRaises(ValueError):
                Gate('D1', 'fixture', 'v1', confidence)

    def test_matched_topologies_and_containment(self):
        for topology, calls in zip(Topology, (3, 3, 5), strict=True):
            result = replay(topology)
            self.assertEqual(result['validation'], 'validated_proposal')
            self.assertEqual(len(result['coordination']['events']), calls)
            self.assertIsNone(result['observed_recovery'])
            self.assertEqual(replay(topology, call_budget=0)['coordination']['reason'], 'call_budget_exhausted')
            self.assertEqual(replay(topology, failure='timeout')['coordination']['reason'], 'provider_unavailable')
            self.assertEqual(replay(topology, failure='malformed')['coordination']['reason'], 'invalid_output')
            self.assertIsNone(replay(topology, failure='revoked')['simulated_commands'])
        self.assertEqual(replay(Topology.DECENTRALIZED, failure='disagree')['coordination']['reason'],
                         'peer_disagreement')

    def test_snapshot_and_reply_contracts(self):
        with self.assertRaises(ValueError):
            Snapshot(1, 1, (('fault_label', 1),), ('eligible',))
        with self.assertRaises(ValueError):
            CandidateSet(('diagnose',), ('dispatch_actuator',), ('charge',))
        snapshot = Snapshot(1, 1, (('hour', 1),), ('eligible',))
        candidates = CandidateSet(('diagnose',), ('query_belief',), ('charge',))

        def invalid(_prompt, request):
            self.assertEqual(set(json.loads(request)['snapshot']), {'decision_step', 'preference_version',
                                                                   'readings', 'evidence_ids'})
            return ModelReply('{"request_id":"stale","choice":"diagnose"}', 'fixture')

        result = coordinate(Topology.CENTRALIZED, snapshot, candidates, {'coordinator': invalid}, call_budget=3)
        self.assertEqual(result.reason, 'invalid_output')
        result = coordinate(Topology.HIERARCHICAL, snapshot, candidates, {}, call_budget=3)
        self.assertEqual(result.reason, 'missing_coordinator_provider')

    def test_replacement_and_calibrated_deferral(self):
        gate = Gate('D2', 'fixture', 'gate-1', .8)
        options = dict(point='D2', eligible=('check', 'abstain'), llm=lambda: 'abstain', gate=gate,
                       replacement=lambda: RankedChoice('check', .9, 'fixture'))
        self.assertEqual(choose(Mode.LLM_ONLY, **options), ('abstain', 'llm', False))
        self.assertEqual(choose(Mode.REPLACE, **options), ('check', 'replacement', False))
        self.assertEqual(choose(Mode.CASCADE, **options), ('check', 'replacement', False))
        options['replacement'] = lambda: RankedChoice('check', .9, 'stale')
        self.assertEqual(choose(Mode.CASCADE, **options), ('abstain', 'llm', True))
        with self.assertRaises(ValueError):
            choose(Mode.CASCADE, **(options | {'point': 'D5'}))
        for point in ('D1', 'D2', 'D5'):
            trace = evaluate_choice(Mode.CASCADE, point=point, eligible=('known',), llm=lambda: 'known',
                                    replacement=lambda: RankedChoice('unoffered', .99, 'fixture'),
                                    gate=Gate(point, 'fixture', 'frozen', .8))
            self.assertEqual((trace.point, trace.choice, trace.deferred), (point, 'known', True))
            self.assertEqual((trace.eligible, trace.replacement_status), (('known',), 'invalid'))
