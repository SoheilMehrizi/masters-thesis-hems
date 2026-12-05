"""Whole-home safety, evidence, and endpoint regression tests."""
from dataclasses import replace
import json
import unittest

from hems_sim.controllers.home_contracts import HomeContract, HomeDecisionSnapshot, summarize_observed
from hems_sim.controllers.home_planning import admit, schedule_candidates
from hems_sim.controllers.rule_based import TEMPERATURE
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomeAction, HomePrediction, HomeHypothesis, HomeTwin
from hems_sim.diagnosis.home import HomeDiagnosis, HYPOTHESES
from hems_sim.experiments.home_runtime import _development_window, run_home


class Nominal:
    def nominal_parameters(self):
        return {'hvac_heating': {'nominal_power': 2.}, 'hvac_cooling': {'nominal_power': 2.},
                'ev_charger': {'max_charging_power': 7.2}, 'ev_battery': {'capacity': 40.},
                'stationary_battery': {'capacity': 10., 'nominal_power': 2., 'depth_of_discharge': 1.,
                    'loss_coefficient': 0., 'capacity_power_curve': [[0., 1.], [1., 1.]],
                    'power_efficiency_curve': [[0., 1.], [1., 1.]]}}


class LinearThermal:
    reference = Nominal()

    def predict(self, opening, heating, cooling, *, heating_scale=1., cooling_scale=1., offset_c=0.):
        return opening.temperature_c + heating * heating_scale - cooling * cooling_scale + offset_c


def sensor(step=20, temperature=23., battery=.5):
    return HomeObservation(step, temperature, battery, .3, True, (('outdoor_dry_bulb_temperature', 10.),))


class HomeWorkflowTests(unittest.TestCase):
    def test_current_violation_can_plan_recovery_without_erasing_violation(self):
        twin = HomeTwin(LinearThermal())
        opening = sensor(temperature=22.)
        contract = HomeContract(ev_deadlines=(31,))
        candidates, result = schedule_candidates(twin, opening, contract, local_step=20,
            hypothesis=HomeHypothesis(), pv_kwh=1., load_kwh=2., import_price=.18)
        self.assertEqual(result['status'], 'scheduled')
        self.assertTrue(candidates)
        self.assertGreater(contract.comfort_loss(opening.temperature_c), 0)
        self.assertTrue(all(contract.comfort_loss(candidate.prediction.temperature_c) < 1e-5 for candidate in candidates))

    def test_authority_is_checked_after_selection(self):
        twin = HomeTwin(LinearThermal())
        opening, contract = sensor(), HomeContract()
        action = HomeAction(0., .25, .5)
        prediction = twin.predict(opening, action, HomeHypothesis(), pv_kwh=1., load_kwh=2.)
        self.assertEqual(admit(opening, action, prediction, contract, twin.nominal,
                               ev_minimum_kwh=12., allowed_actions=frozenset({'hvac', 'ev'})), 'authority_denied')

    def test_missing_or_nonfinite_predictions_are_rejected(self):
        twin = HomeTwin(LinearThermal())
        opening = sensor()
        prediction = twin.predict(opening, HomeAction(), HomeHypothesis(), pv_kwh=0., load_kwh=2.)
        for invalid in (replace(prediction, supported=False), replace(prediction, grid_kwh=float('nan'))):
            self.assertTrue(admit(opening, HomeAction(), invalid, HomeContract(), twin.nominal,
                                 ev_minimum_kwh=12., allowed_actions=frozenset({'hvac', 'battery', 'ev'})))

    def test_ev_disconnection_and_storage_saturation_fail_closed(self):
        twin = HomeTwin(LinearThermal())
        opening = replace(sensor(), ev_connected=False)
        prediction = twin.predict(opening, HomeAction(ev=.2), HomeHypothesis(), pv_kwh=0., load_kwh=2.)
        self.assertEqual(admit(opening, HomeAction(ev=.2), prediction, HomeContract(), twin.nominal,
            ev_minimum_kwh=12., allowed_actions=frozenset({'hvac', 'battery', 'ev'})), 'ev_disconnected')
        self.assertFalse(twin.predict(sensor(battery=.99), HomeAction(battery=1.), HomeHypothesis(),
                                      pv_kwh=0., load_kwh=2.).supported)

    def test_timestamp_and_public_context_rejection(self):
        with self.assertRaises(ValueError):
            replace(sensor(), meters=(('pv_kwh', 1.),), meter_source_step=20)
        with self.assertRaises(ValueError):
            HomeDecisionSnapshot(20, 1, ((TEMPERATURE, 23.),), ('public',), json.dumps({'fault_label': 'secret'}))

    def test_held_out_and_invalid_ablation_are_not_executed(self):
        from unittest import mock
        from hems_sim.paths import ROOT as _root
        with mock.patch('hems_sim.experiments.protocol_freeze.FREEZE_PATH', _root / 'no-freeze.json'):
            with self.assertRaises(ValueError):  # held-out locked without a protocol freeze
                _development_window('test', 6744, 32, 2022)
        with self.assertRaises(ValueError):
            run_home(method='single_action')
        with self.assertRaises(ValueError):
            run_home(method='passive_only')

    def test_joint_diagnosis_consumes_each_interval_once(self):
        opening = sensor()
        meters = tuple((name, 0.) for name in ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh'))
        settled = replace(opening, step=21, meters=meters, meter_source_step=20)
        predictions = [HomePrediction(23., 5., 12., 0., 0., 0., 0., 0., True)] * len(HYPOTHESES)
        for mode in ('scm', 'rule'):
            model = HomeDiagnosis('opaque', 20)
            result = model.update(opening, settled, predictions, battery_capacity_kwh=10., mode=mode)
            self.assertEqual(result['calibration_status'], 'not_calibrated_for_final_evaluation')
            with self.assertRaises(ValueError):
                model.update(opening, settled, predictions, battery_capacity_kwh=10., mode=mode)
        # The static Bayesian baseline needs its own fit-split scales.
        with self.assertRaises(ValueError):
            HomeDiagnosis('opaque', 20).update(opening, settled, predictions, battery_capacity_kwh=10., mode='bayes')
        from hems_sim.diagnosis.bayes_baseline import MINIMUM_MARGIN, MINIMUM_PROBABILITY, SCHEMA
        from hems_sim.diagnosis.home_calibration import CHANNELS
        states = [h.name for h in HYPOTHESES if h.name != 'thermal-offset']
        policy = dict(schema=SCHEMA, states=states, scales=dict.fromkeys(CHANNELS, .05), held_out_used=False,
                      minimum_probability=MINIMUM_PROBABILITY, minimum_margin=MINIMUM_MARGIN)
        model = HomeDiagnosis('opaque', 20, bayes_policy=policy)
        result = model.update(opening, settled, predictions, battery_capacity_kwh=10., mode='bayes')
        self.assertEqual(result['calibration_status'], 'fit_split_gaussian_scales')
        self.assertAlmostEqual(sum(model.ranking_weights()), 1.)
        with self.assertRaises(ValueError):
            model.update(opening, settled, predictions, battery_capacity_kwh=10., mode='bayes')

    def test_diagnosis_rejects_incomplete_and_unsupported_evidence_without_mutation(self):
        opening = sensor()
        meters = tuple((name, 0.) for name in ('heating_kwh', 'cooling_kwh', 'ev_grid_kwh', 'battery_terminal_kwh'))
        settled = replace(opening, step=21, meters=meters, meter_source_step=20)
        predictions = [HomePrediction(23., 5., 12., 0., 0., 0., 0., 0., True)] * len(HYPOTHESES)
        model = HomeDiagnosis('opaque', 20)
        initial = model.state
        for values in (predictions[:-1], predictions + predictions[:1]):
            with self.assertRaises(ValueError):
                model.update(opening, settled, values, battery_capacity_kwh=10.)
        for invalid in (replace(predictions[0], supported=False),
                        replace(predictions[0], temperature_c=float('nan'))):
            result = model.update(opening, settled, [invalid] + predictions[1:], battery_capacity_kwh=10.)
            self.assertEqual(result['reason'], 'unsupported_response_predictions')
            self.assertEqual(model.state, initial)
        result = model.update(opening, replace(settled, meters=meters[:-1]), predictions, battery_capacity_kwh=10.)
        self.assertEqual(result['reason'], 'missing_response_meters')
        self.assertEqual(model.state, initial)
        with self.assertRaises(ValueError):
            model.update(replace(opening, step=19), settled, predictions, battery_capacity_kwh=10.)
        with self.assertRaises(ValueError):
            model.update(opening, settled, predictions, battery_capacity_kwh=10., mode='unsupported')
        self.assertEqual(model.state, initial)

    def test_recovery_requires_full_window_deadlines_and_independent_eligibility(self):
        contract = HomeContract(ev_deadlines=(31,))
        rows = [dict(scored=True, local_step=t, comfort_degree_hours=0., physical_ok=True, authority_ok=True,
                     ev_shortfall_kwh=0., grid_kwh=1., energy_cost=.18, fallback=None) for t in (28, 29, 30)]
        measured = summarize_observed(rows, contract, end_step=31, handover_violated=True)
        self.assertTrue(measured['observed_contract_restored'])
        self.assertIsNone(measured['verified_recovery'])
        certified = summarize_observed(rows, contract, end_step=31, handover_violated=True, recoverability='recoverable')
        self.assertTrue(certified['verified_recovery'])
        rows[-1]['ev_shortfall_kwh'] = None
        self.assertFalse(summarize_observed(rows, contract, end_step=31, handover_violated=True,
                                          recoverability='recoverable')['verified_recovery'])
        rows[-1]['ev_shortfall_kwh'] = 0.
        self.assertFalse(summarize_observed(rows[:-1], contract, end_step=31, handover_violated=True,
                                          recoverability='recoverable')['verified_recovery'])


if __name__ == '__main__':
    unittest.main()
