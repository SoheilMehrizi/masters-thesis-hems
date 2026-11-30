"""Conditional home execution must not resend or bypass observed-time/authority gates."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hems_sim.controllers.home_execution import HomeDispatchRequest, execute, verify
from hems_sim.controllers.execution_log import ExecutionLog, DispatchId
from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.controllers.intervention import InterventionPlan, Operation, Step, Stop
from hems_sim.diagnosis.joint_filter import digest
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomeAction, HomeHypothesis, HomePrediction


class Twin:
    nominal = {'stationary_battery': {'capacity': 10.}, 'ev_battery': {'capacity': 40.}}

    def predict(self, opening, action, hypothesis, **_forecasts):
        return HomePrediction(opening.temperature_c + action.hvac, opening.battery_soc * 10 + action.battery,
                              opening.ev_soc * 40 + action.ev, 1., 0., 0., action.battery, action.ev, True)


def fixture():
    opening = HomeObservation(20, 23., .5, .3, True, ())
    evidence = digest(opening)
    plan = InterventionPlan('plan', 'episode', 1, evidence, 20, 22, (
        Step('first', Operation.RESCHEDULE, 'second', Stop.REPLAN),
        Step('second', Operation.RESCHEDULE, Stop.REPLAN, Stop.ESCALATE)))
    request = HomeDispatchRequest('episode', evidence, 0, opening, HomeContract(ev_target_soc=.3, ev_deadlines=(21,)),
                                  HomeAction(.1, .1, .1), HomeHypothesis(), 20, 0., 1., 12.)
    settled = replace(opening, step=21, ev_soc=.3025, battery_soc=.51, temperature_c=23.1,
                      meters=(('grid_kwh', 1.), ('settled_temperature_c', 23.1),
                              ('ev_end_soc', .3025)), meter_source_step=20)
    return plan, request, settled


class HomeExecutionTests(unittest.TestCase):
    def test_deadline_and_observation_binding_cannot_be_weakened_by_request(self):
        plan, request, _ = fixture()
        with TemporaryDirectory() as directory:
            log = ExecutionLog(Path(directory) / 'execution.sqlite')
            attempts = []
            def deliver(key, action):
                attempts.append(key)
                return 'accepted'
            options = dict(allowed_actions=frozenset({'hvac', 'battery', 'ev'}), deliver=deliver)
            due = replace(request, contract=replace(request.contract, ev_target_soc=.8))
            self.assertEqual(execute(log, plan, due, Twin(), **options)[0], 'predicted_ev_service_violation')
            bad = replace(request, origin_evidence_id='unbound')
            self.assertEqual(execute(log, replace(plan, plan_id='unbound', evidence_id='unbound'), bad, Twin(), **options)[0],
                             'stale_opening_evidence')
            self.assertEqual(execute(log, plan, replace(request, forecast_issue_step=19), Twin(), **options)[0],
                             'stale_or_invalid_forecast')
            self.assertFalse(attempts)

    def test_rejected_attempt_allows_replan_but_not_past_or_uncertain_replay(self):
        with TemporaryDirectory() as directory:
            log = ExecutionLog(Path(directory) / 'execution.sqlite')
            rejected = DispatchId('episode', 'rejected', 'one')
            self.assertEqual(log.claim(rejected, 'first', cutoff=20), 'claimed')
            log.acknowledge(rejected, 'rejected')
            self.assertEqual(log.claim(DispatchId('episode', 'replacement', 'one'), 'second', cutoff=20), 'claimed')
            with self.assertRaisesRegex(ValueError, 'already claimed'):
                log.claim(DispatchId('episode', 'unknown', 'one'), 'third', cutoff=20)
            with self.assertRaisesRegex(ValueError, 'Stale'):
                log.claim(DispatchId('episode', 'past', 'one'), 'past', cutoff=19)

    def test_stages_restart_observation_and_fresh_replan(self):
        plan, request, settled = fixture()
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'dispatch.sqlite'
            sends = []
            def deliver(key, action):
                sends.append((key, action))
                return 'accepted'
            options = dict(allowed_actions=frozenset({'hvac', 'battery', 'ev'}), deliver=deliver)
            log = ExecutionLog(path)
            status, key = execute(log, plan, request, Twin(), **options)
            self.assertEqual(status, 'accepted')
            self.assertTrue(log.payload_id(key).startswith(digest(request) + ':'))
            self.assertEqual(execute(ExecutionLog(path), plan, request, Twin(), **options)[0], 'accepted')
            self.assertEqual(len(sends), 1)
            self.assertEqual(execute(log, plan, replace(request, action=HomeAction()), Twin(), **options)[0],
                             'dispatch_request_mismatch')
            self.assertEqual(verify(log, key, request, replace(settled, meters=settled.meters[:-1])), 'awaiting_observation')
            self.assertEqual(verify(log, key, request, settled), 'verified')
            self.assertEqual(execute(log, plan, request, Twin(), **options)[0], 'observation_boundary_mismatch')
            following = replace(request, opening=settled, forecast_issue_step=21)
            self.assertEqual(execute(log, plan, following, Twin(), **(options | {'allowed_actions': frozenset()}))[0],
                             'authority_denied')
            status, key = execute(ExecutionLog(path), plan, following, Twin(), **options)
            self.assertEqual(status, 'accepted')
            self.assertEqual(verify(log, key, following, replace(settled, step=22, meter_source_step=21)), 'verified')
            self.assertEqual(execute(log, plan, following, Twin(), **options)[0], 'replan')
            with self.assertRaisesRegex(ValueError, 'cutoff already claimed'):
                duplicate = replace(plan, plan_id='duplicate', evidence_id=digest(settled), issued_step=21)
                execute(log, duplicate, replace(following, origin_evidence_id=digest(settled)), Twin(), **options)
            current = replace(settled, step=22, meter_source_step=21)
            fresh_request = replace(following, opening=current, forecast_issue_step=22, origin_evidence_id=digest(current))
            fresh = replace(plan, plan_id='fresh', evidence_id=digest(current), issued_step=22,
                            steps=(Step('new', Operation.RESCHEDULE, Stop.VERIFY, Stop.REPLAN),))
            self.assertEqual(execute(log, fresh, fresh_request, Twin(), **options)[0], 'accepted')
            with self.assertRaises(ValueError):
                execute(log, fresh, replace(fresh_request, contract=replace(request.contract, comfort_high_c=24.)), Twin(), **options)

    def test_uncertain_delivery_and_unsafe_fallback_never_resend(self):
        plan, request, _ = fixture()
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'dispatch.sqlite'
            sends = []
            def lost(key, action):
                sends.append(key)
                raise TimeoutError
            options = dict(allowed_actions=frozenset({'hvac', 'battery', 'ev'}), deliver=lost)
            log = ExecutionLog(path)
            unsafe = replace(request, contract=replace(request.contract, import_limit_kw=.1), best_effort_reason='infeasible')
            self.assertEqual(execute(log, replace(plan, plan_id='unsafe'), unsafe, Twin(), **options)[0], 'predicted_import_violation')
            self.assertFalse(sends)
            self.assertEqual(execute(log, plan, request, Twin(), **options)[0], 'reconciliation_required')
            self.assertEqual(execute(ExecutionLog(path), plan, request, Twin(), **options)[0], 'reconciliation_required')
            self.assertEqual(len(sends), 1)
