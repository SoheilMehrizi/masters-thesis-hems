"""Exercise the diagnosis decision and intervention contracts."""

from dataclasses import asdict, replace
from contextlib import closing
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hems_sim.controllers.intervention import (
    CandidateLoss, InterventionPlan, Operation, Outcome, Step, Stop, Variant,
    authorize_dispatch, plan_from_record, rank_candidates, select_candidate, validate_structure,
)
from hems_sim.controllers.execution_log import DispatchId, ExecutionLog, execute_entry_schedule, next_branch, resume_schedule
from hems_sim.controllers.execution_log import verify_interval
from hems_sim.controllers.mpc import Interval, Model, Request, solve
from hems_sim.controllers.rule_based import CHARGER
from hems_sim.diagnosis.dependent_inference import ContextModel, DependentInference, EvidenceItem, JointEvidence, JointParameters
from hems_sim.diagnosis.disposition import CalibrationRow, DecisionPolicy, diagnose, select_probability_floor
from hems_sim.diagnosis.baselines import Signature, categorical_likelihood, rule_weights
from hems_sim.diagnosis.graph_metadata import load_graph, public_graph
from hems_sim.diagnosis.joint_filter import EvidenceStamp, JointFilter, JointState, StateSpace
from hems_sim.diagnosis.probe_value import evaluate_probe


class DiagnosisTests(unittest.TestCase):
    def test_threshold_selection_requires_unknown_group_support(self):
        rows = tuple(CalibrationRow(group, label, label, .9, True)
                     for group in ('winter', 'spring') for label in ('healthy', 'diagnosed', 'unknown'))
        rows += (CalibrationRow('spring', 'healthy', 'diagnosed', .7, False),)
        options = dict(maximum_risk=0, minimum_groups=2)
        self.assertEqual(select_probability_floor(rows, (.6, .8, .95), **options), .8)
        self.assertIsNone(select_probability_floor(tuple(row for row in rows if row.expected != 'unknown'),
                                                   (.8,), **options))
        for invalid in (replace(rows[0], correct=False), replace(rows[0], correct='yes'),
                        replace(rows[0], expected='unsupported', predicted='unsupported')):
            with self.assertRaises(ValueError):
                select_probability_floor((invalid,) + rows[1:], (.8,), **options)
    def test_matched_categorical_baselines(self):
        space = StateSpace('fixture', (JointState('healthy'), JointState('drift', ('bias',))))
        filter_ = JointFilter(space)
        belief = filter_.initialize(1, (.5, .5))
        item = Signature('issue_consistency', 'offset', EvidenceStamp('issued', 1))
        rules = {('issue_consistency', 'offset'): 'drift'}
        self.assertEqual(rule_weights((item,), rules, ('healthy', 'drift')), (False, True))
        tables = {'issue_consistency': ({'offset': .1, 'normal': .9}, {'offset': .9, 'normal': .1})}
        likelihood = categorical_likelihood(belief, (item,), tables, version='fixture')
        self.assertAlmostEqual(filter_.condition(belief, likelihood).posterior.probabilities[1], .9)
        self.assertIsNone(categorical_likelihood(belief, (replace(item, value='unrecognized'),), tables,
                                                 version='fixture'))

    def test_versioned_graph_consumer_contract(self):
        graph = load_graph()
        self.assertTrue(graph.version and graph.sha256)
        self.assertEqual((len(graph.nodes), len(graph.edges), len(graph.persistent_nodes)), (57, 128, 10))
        self.assertTrue(any(edge.condition == 'validated_settled_load_guard' for edge in graph.edges))
        published = public_graph()
        private = {node.id for node in graph.nodes if node.access == 'evaluator_only'}
        self.assertTrue(private and not private.intersection(node.id for node in published.nodes))
        self.assertFalse(any(edge.target in private for edge in published.edges))
        self.assertEqual(next(node.unit for node in published.nodes if node.id == 'temperature'), 'degC')
        ev_edge = next(edge for edge in published.edges if (edge.source, edge.target) ==
                       ('ev_charge_limit', 'ev_delivery'))
        self.assertEqual(ev_edge.uncertainty, 'fixture_scope_only')

    def test_probe_value_and_burden(self):
        settings = dict(cost=.1, risk_cost=.1, admissible=True)
        prior, losses = (.5, .5), ((0, 1), (1, 0))
        result = evaluate_probe(prior, ((1, 0), (0, 1)), losses, **settings)
        self.assertEqual(result.status, 'positive_value')
        self.assertAlmostEqual(result.net_value, .3)
        self.assertEqual(evaluate_probe(prior, ((.5, .5), (.5, .5)), losses, **settings).status, 'prefer_passive')
        self.assertEqual(evaluate_probe(prior, None, losses, **settings).status, 'unsupported_evidence_model')

    def test_known_unknown_and_abstention(self):
        space = StateSpace('test', (JointState('healthy'), JointState('a', ('a',)),
                                    JointState('both', ('a', 'b')), JointState('other', unmodeled=True)))
        context = ContextModel('fixture', tuple(((i, 1),) for i in range(4)), ('fixture-v1',))
        inference = DependentInference(JointParameters('fixture', space, (.25,) * 4, (context,)))
        state = inference.initialize(episode_id='case', start_step=0, context_id='fixture')
        policy = DecisionPolicy('fixture-v1', inference.parameter_id, frozenset({'fixture'}), .75, .1)
        item = EvidenceItem('case', EvidenceStamp('reading', 0), ('source',))
        block = JointEvidence('case', inference.parameter_id, 'fixture', 0, 'fixture-v1', (item,))
        for index, status, causes in ((0, 'healthy', ()), (1, 'diagnosed', ('a',)),
                                      (2, 'diagnosed', ('a', 'b')), (3, 'unknown', ())):
            result = inference.condition(state, replace(block, weights=tuple(10 if j == index else 1 for j in range(4))))
            initial = result.state.belief
            decision = diagnose(inference, result, policy)
            self.assertEqual((decision.status, decision.causes), (status, causes))
            self.assertEqual(result.state.belief, initial)
            self.assertEqual(diagnose(inference, result, replace(policy, supported_contexts=frozenset())).reason,
                             'uncalibrated_context')
        for weights, version, reason in (((1, 1, 1, 1), 'fixture-v1', 'ambiguous_assignment'),
                                          ((0, 0, 0, 0), 'fixture-v1', 'inconsistent_evidence'),
                                          ((), 'unsupported', 'unsupported_evidence')):
            result = inference.condition(state, replace(block, weights=weights, version=version))
            self.assertEqual(diagnose(inference, result, policy).reason, reason)
        self.assertEqual(diagnose(inference, inference.condition(state), policy).reason, 'missing_evidence')


class InterventionTests(unittest.TestCase):
    def test_legacy_dispatch_database_is_preserved(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'legacy.sqlite'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE dispatch (episode TEXT, plan TEXT, step TEXT, '
                           'payload_id TEXT NOT NULL, acknowledgement TEXT, verification TEXT, '
                           'PRIMARY KEY (episode, plan, step))')
                db.execute("INSERT INTO dispatch VALUES ('episode', 'plan', 'one', 'digest', 'accepted', 'verified')")
            log = ExecutionLog(path)
            key = DispatchId('episode', 'plan', 'one')
            self.assertEqual(log.status(key), 'verified')
            self.assertIsNone(log.cutoff(key))
            self.assertEqual(ExecutionLog(path).status(key), 'verified')
            new_key = DispatchId('episode', 'plan', 'two')
            self.assertEqual(log.claim(new_key, 'new', cutoff=3), 'claimed')
            self.assertEqual(ExecutionLog(path).cutoff(new_key), 3)

    def test_dispatch_reconciliation_and_restart(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.sqlite'
            key = DispatchId('episode', 'plan', 'one')
            self.assertEqual(ExecutionLog(path).claim(key, 'digest'), 'claimed')
            restarted = ExecutionLog(path)
            self.assertEqual(restarted.claim(key, 'digest'), 'reconciliation_required')
            with self.assertRaises(ValueError):
                restarted.claim(key, 'other')
            with self.assertRaises(ValueError):
                restarted.verify(key, 'verified')
            restarted.acknowledge(key, 'accepted')
            self.assertEqual(restarted.claim(key, 'digest'), 'accepted')
            restarted.verify(key, 'verified')
            self.assertEqual(ExecutionLog(path).claim(key, 'digest'), 'verified')

    def test_structural_and_dispatch_gates(self):
        one = Step('schedule', Operation.RESCHEDULE, Stop.VERIFY, 'clarify')
        two = Step('clarify', Operation.CLARIFY, Stop.ESCALATE, Stop.ESCALATE)
        plan = InterventionPlan('plan', 'episode', 1, 'evidence', 0, 1, (one, two))
        binding = dict(episode_id='episode', preference_version=1, evidence_id='evidence', cutoff=0)
        self.assertEqual(validate_structure(plan, **binding), '')
        self.assertEqual(plan_from_record(json.loads(json.dumps(asdict(plan)))), plan)
        self.assertEqual(validate_structure(plan, **(binding | {'preference_version': 2})), 'stale_plan_binding')
        cyclic = replace(plan, steps=(one, replace(two, on_failure='schedule')))
        self.assertEqual(validate_structure(cyclic, **binding), 'non_forward_branch')
        self.assertEqual(validate_structure(plan, **(binding | {'cutoff': 2})), 'invalid_plan_window')
        invalid = replace(plan, steps=(replace(one, on_failure=[]), two))
        self.assertEqual(validate_structure(invalid, **binding), 'dangling_branch')
        model = Model('fixture', .9, 1, 1, 3, 3, 2, 8, .9, .9, 4, 20, 1)
        request = Request(0, 1, 'fixture', 0, model, 23, 0, 10,
                          (Interval(0, 23, 0, 0, .2, ev_connected=True),), (None, None), 1, 12)
        schedule = solve(request)
        self.assertGreater(authorize_dispatch(request, schedule, allowed_actions=frozenset({CHARGER}))[0][CHARGER], 0)
        commands, status = authorize_dispatch(request, schedule, allowed_actions=frozenset())
        self.assertEqual(status, 'actuator_authority_denied')
        self.assertFalse(any(commands.values()))
        attempts = []

        def lose_acknowledgement(key, payload):
            attempts.append((key, payload))
            raise TimeoutError

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.sqlite'
            args = dict(episode_id='episode', evidence_id='evidence', allowed_actions=frozenset({CHARGER}),
                        deliver=lose_acknowledgement)
            self.assertEqual(execute_entry_schedule(ExecutionLog(path), plan, request, schedule, **args),
                             'reconciliation_required')
            self.assertEqual(execute_entry_schedule(ExecutionLog(path), plan, request, schedule, **args),
                             'reconciliation_required')
        self.assertEqual(len(attempts), 1)
        self.assertIsNone(next_branch(one, 'accepted'))
        self.assertIsNone(next_branch(one, 'reconciliation_required'))
        self.assertEqual(next_branch(one, 'verified'), Stop.VERIFY)
        self.assertEqual(next_branch(one, 'failed_verification'), 'clarify')

        following = replace(two, operation=Operation.RESCHEDULE, on_success=Stop.REPLAN)
        staged = replace(plan, steps=(replace(one, on_success='clarify'), following))
        sends = []

        def accept(key, payload):
            sends.append((key.step_id, payload.cutoff))
            return 'accepted'

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.sqlite'
            log = ExecutionLog(path)
            args = dict(args, deliver=accept)
            self.assertEqual(resume_schedule(log, staged, request, schedule, **args), 'accepted')
            self.assertEqual(resume_schedule(log, staged, request, schedule, **args), 'accepted')
            first_id = DispatchId('episode', 'plan', 'schedule')
            self.assertEqual(verify_interval(log, first_id, replace(request, ev_target_kwh=11),
                                             observed_step=1, ev_energy_kwh=12), 'verification_request_mismatch')
            self.assertEqual(verify_interval(log, first_id, request, observed_step=0, ev_energy_kwh=12),
                             'observation_boundary_mismatch')
            self.assertEqual(verify_interval(log, first_id, request, observed_step=1), 'awaiting_observation')
            self.assertEqual(verify_interval(log, first_id, request, observed_step=1, ev_energy_kwh=12), 'verified')
            self.assertEqual(resume_schedule(ExecutionLog(path), staged, request, schedule, **args),
                             'observation_boundary_mismatch')
            self.assertEqual(sends, [('schedule', 0)])
            later = replace(request, step=1, forecast_issue_step=1, ev_deadline=2,
                            intervals=(replace(request.intervals[0], step=1),))
            self.assertEqual(resume_schedule(ExecutionLog(path), staged, later, solve(later), **args), 'accepted')
            with self.assertRaises(ValueError):
                resume_schedule(log, replace(staged, expires_step=2), later, solve(later), **args)
            log.verify(DispatchId('episode', 'plan', 'clarify'), 'verified')
            self.assertEqual(resume_schedule(log, staged, later, solve(later), **args), 'replan')
        self.assertEqual(sends, [('schedule', 0), ('clarify', 1)])

    def test_expected_and_robust_ranking(self):
        candidates = (CandidateLoss('risky', (Outcome(0, 0, 1), Outcome(0, 10, 1)), True),
                      CandidateLoss('steady', (Outcome(0, 4, 9), Outcome(0, 4, 9)), True),
                      CandidateLoss('late', (Outcome(1, 0, 0), Outcome(1, 0, 0)), True),
                      CandidateLoss('forbidden', (Outcome(0, 0, 0), Outcome(0, 0, 0)), False))
        self.assertEqual(rank_candidates(candidates, (.8, .2), objective='expected'), ('risky', 'steady', 'late'))
        self.assertEqual(rank_candidates(candidates, (.8, .2), objective='robust'), ('steady', 'risky', 'late'))
        arguments = dict(belief=(.8, .2), diagnosis_free_prior=(.5, .5), objective='expected',
                         operation_counts={'risky': 2, 'steady': 1, 'late': 1, 'forbidden': 1})
        self.assertEqual(select_candidate(candidates, variant=Variant.CORE, **arguments), 'risky')
        self.assertEqual(select_candidate(candidates, variant=Variant.DIAGNOSIS_FREE, **arguments), 'steady')
        self.assertEqual(select_candidate(candidates, variant=Variant.NO_TWIN_RANKING, **arguments), 'risky')
        self.assertEqual(select_candidate(candidates, variant=Variant.SINGLE_ACTION, **arguments), 'steady')
        self.assertFalse(Variant.PASSIVE_ONLY.allows_probe)
