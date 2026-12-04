"""Regression tests for the 2026-12-04 audit fixes."""
import json
import unittest

from hems_sim.controllers.agent_workflow import KEEP_SCHEDULE, CandidateSet, Snapshot, Topology, coordinate
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.home_contracts import EV_TOLERANCE_KWH, HomeContract, summarize_observed
from hems_sim.diagnosis.disposition import Diagnosis
from hems_sim.evaluation.diagnostic_metrics import gate_interventions, gate_outcomes


SNAPSHOT = Snapshot(100, 1, (('indoor_dry_bulb_temperature', 22.),), ('evidence-1',))


def scripted(choices):
    def provider(_prompt, body):
        request = json.loads(body)
        return ModelReply(json.dumps({'request_id': request['request_id'], 'choice': choices[request['point']]}), 'test')
    return provider


def tool(status):
    return lambda _choice: Diagnosis(status, 'scm_' + status, 'episode', 100, 'test-policy', None)


class DecisionPointD2Test(unittest.TestCase):
    candidates = CandidateSet(('diagnose', 'replan', KEEP_SCHEDULE), ('query_belief', 'abstain'), ('a', 'b'))

    def run_with(self, choices, status='hypothesis', topology=Topology.HIERARCHICAL):
        providers = {role: scripted(choices) for role in ('coordinator', 'diagnosis', 'intervention')}
        return coordinate(topology, SNAPSHOT, self.candidates, providers, call_budget=6,
                          diagnostic_tool=tool(status))

    def test_supported_diagnosis_reaches_d5(self):
        result = self.run_with({'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'b'})
        self.assertEqual((result.status, result.proposal_id), ('proposal', 'b'))
        self.assertEqual([e.point for e in result.events], ['D1', 'D2', 'D5'])

    def test_abstaining_diagnosis_falls_back(self):
        result = self.run_with({'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'b'}, status='abstain')
        self.assertEqual((result.status, result.proposal_id), ('fallback', None))

    def test_d2_abstention_falls_back(self):
        result = self.run_with({'D1': 'diagnose', 'D2': 'abstain', 'D5': 'b'})
        self.assertEqual((result.status, result.reason), ('fallback', 'diagnostic_abstention'))

    def test_replan_skips_d2(self):
        result = self.run_with({'D1': 'replan', 'D2': 'abstain', 'D5': 'a'})
        self.assertEqual([e.point for e in result.events], ['D1', 'D5'])
        self.assertEqual(result.proposal_id, 'a')

    def test_decentralized_fits_budget(self):
        result = self.run_with({'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'a'}, topology=Topology.DECENTRALIZED)
        self.assertEqual(len(result.events), 5)
        self.assertEqual(result.proposal_id, 'a')


class GateOutcomeTest(unittest.TestCase):
    def test_categories_counted_once_per_hour(self):
        decisions = [dict(local=13, gate=['flagged_service:x']),
                     dict(local=14, gate=['rejected_selection:predicted_comfort_violation',
                                          'flagged_service:predicted_comfort_violation']),
                     dict(local=15, gate=['flagged_service:a', 'flagged_service:b']),
                     dict(local=16, gate=[])]
        counts = gate_outcomes(decisions)
        self.assertEqual(counts['rejected_selection'], 1)
        self.assertEqual(counts['flagged_service'], 2)
        self.assertEqual(counts['blocked_physical'], 0)

    def test_old_records_return_none(self):
        self.assertIsNone(gate_outcomes([dict(local=14, fallback='x')]))
        self.assertEqual(gate_interventions([dict(local=14, fallback='x')]), {'x': 1})


class EvToleranceTest(unittest.TestCase):
    def rows(self, shortfall):
        return [dict(local_step=t, scored=True, comfort_degree_hours=0., physical_ok=True, authority_ok=True,
                     ev_shortfall_kwh=shortfall if t + 1 == 31 else None, grid_kwh=0., energy_cost=0., fallback=None)
                for t in range(14, 32)]

    def test_shared_tolerance(self):
        contract = HomeContract(ev_deadlines=(31,))
        inside = summarize_observed(self.rows(EV_TOLERANCE_KWH * .9), contract, end_step=32, handover_violated=False)
        outside = summarize_observed(self.rows(EV_TOLERANCE_KWH * 1.1), contract, end_step=32, handover_violated=False)
        self.assertTrue(inside['observed_contract_restored'])
        self.assertFalse(outside['observed_contract_restored'])


try:  # needs CityLearn/torch (Windows .venv)
    from hems_sim.experiments.home_runtime import noise_stream, NOISE_MISSING, NOISE_SENSOR
except ImportError:  # pragma: no cover
    noise_stream = None


@unittest.skipIf(noise_stream is None, 'runtime dependencies not installed')
class CommonRandomNumbersTest(unittest.TestCase):
    def test_streams_independent_of_consumption(self):
        a = noise_stream(2022, 4344, 5, NOISE_SENSOR).normal(size=4)
        noise_stream(2022, 4344, 5, NOISE_MISSING).random()  # another channel's draw
        b = noise_stream(2022, 4344, 5, NOISE_SENSOR).normal(size=4)
        self.assertTrue((a == b).all())
        self.assertFalse((a == noise_stream(2022, 4344, 6, NOISE_SENSOR).normal(size=4)).all())


if __name__ == '__main__':
    unittest.main()


try:  # needs torch (Windows .venv)
    from dataclasses import replace as _replace
    from hems_sim.diagnosis.home import HomeDiagnosis, HYPOTHESES
    from hems_sim.simulation.home_observations import HomeObservation
    from hems_sim.twins.home import HomePrediction
except ImportError:  # pragma: no cover
    HomeDiagnosis = None


@unittest.skipIf(HomeDiagnosis is None, 'diagnosis dependencies not installed')
class DiagnosisAblationTest(unittest.TestCase):
    def update(self, ablations, far=False):
        opening = HomeObservation(20, 23., .5, .3, True, (('outdoor_dry_bulb_temperature', 10.),))
        meters = tuple((key, 0.) for key in ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh'))
        settled = _replace(opening, step=21, meter_source_step=20, meters=meters)
        exact = HomePrediction(23., 5., 12., 0., 0., 0., 0., 0., True)
        miss = 5. if far else 0.
        predictions = [_replace(exact, heating_kwh=miss + .01 * i) for i in range(len(HYPOTHESES))]
        return HomeDiagnosis('opaque', 20, ablations=ablations).update(opening, settled, predictions,
                                                                       battery_capacity_kwh=10.)

    def test_no_abstention_always_names_a_known_cause(self):
        self.assertEqual(self.update((), far=True)['status'], 'unknown')
        self.assertEqual(self.update(('no_abstention',), far=True)['status'], 'hypothesis')
        self.assertEqual(self.update(('no_abstention',))['status'], 'hypothesis')

    def test_unknown_ablation_rejected(self):
        with self.assertRaises(ValueError):
            HomeDiagnosis('opaque', 20, ablations=('no_memory',))


if noise_stream is not None:
    from hems_sim.experiments.home_runtime import (INTERMITTENT, biased, intermittent_active, oracle_hypothesis)


@unittest.skipIf(noise_stream is None, 'runtime dependencies not installed')
class NewScenarioTest(unittest.TestCase):
    def test_intermittent_alternates_from_onset(self):
        self.assertEqual([intermittent_active('intermittent_ev_power', t, 16) for t in range(15, 20)],
                         [False, True, False, True, False])
        self.assertEqual(oracle_hypothesis('intermittent_ev_power', 18, 16).ev_power_scale, .5)
        self.assertEqual(oracle_hypothesis('intermittent_ev_power', 17, 16).ev_power_scale, 1.)

    def test_sequential_truth_grows(self):
        self.assertEqual(oracle_hypothesis('sequential_heating_then_ev', 17, 16).causes, ('heating_scale',))
        self.assertEqual(oracle_hypothesis('sequential_heating_then_ev', 20, 16).causes,
                         ('ev_power_scale', 'heating_scale'))
        self.assertEqual(oracle_hypothesis('sequential_heating_then_ev', 15, 16).causes, ())

    def test_sensor_bias_shifts_controller_view_only_of_temperature(self):
        observation = HomeObservation(21, 22., .5, .3, True, (('outdoor_dry_bulb_temperature', 10.),),
                                      (('settled_temperature_c', 22.), ('heating_kwh', 1.)), 20)
        view = biased(observation, .7)
        self.assertAlmostEqual(view.temperature_c, 22.7)
        self.assertEqual(dict(view.meters), {'settled_temperature_c': 22.7, 'heating_kwh': 1.})
