"""H-S1 conditional multi-step plans: rollout isolation, continuations, preconditions,
plan structure and an end-to-end committed episode."""
import os
import unittest

from hems_sim.controllers.home_horizon import (HorizonState, _better, continuations, preconditions_hold,
                                               thermal_rollout)
from hems_sim.controllers.intervention import InterventionPlan, Operation, Step, Stop, validate_structure
from hems_sim.controllers.rule_based import OUTDOOR, TEMPERATURE
from hems_sim.simulation.home_observations import HomeObservation
from hems_sim.twins.home import HomeAction


class StubReference:
    feature_names = (TEMPERATURE, OUTDOOR, 'heating_demand', 'cooling_demand')
    lookback = 2

    def nominal_parameters(self):
        return {'hvac_heating': {'nominal_power': 4., 'efficiency': 1., 'target_heating_temperature': 45.},
                'hvac_cooling': {'nominal_power': 4., 'efficiency': 1., 'target_cooling_temperature': 8.}}

    def recurrent_window(self, rows, hidden=None):
        # Next temperature = last indoor + 0.1 * (heating - cooling demand); hidden counts calls.
        last = rows[-1]
        return rows[-1][0] + .1 * (last[2] - last[3]), (hidden or 0) + 1


class StubThermal:
    def __init__(self):
        self.reference = StubReference()
        self.next_step = 5
        self._history = [{TEMPERATURE: 20., OUTDOOR: 5., 'heating_demand': 0., 'cooling_demand': 0.}] * 2
        self._hidden = None


def opening(**overrides):
    base = dict(step=5, temperature_c=20., battery_soc=.5, ev_soc=.4, ev_connected=True,
                thermal_features=((OUTDOOR, 5.),))
    return HomeObservation(**dict(base, **overrides))


class RolloutTest(unittest.TestCase):
    def test_rollout_chains_hours_and_leaves_twin_state_untouched(self):
        thermal = StubThermal()
        history, hidden = list(thermal._history), thermal._hidden
        temperatures = thermal_rollout(thermal, opening(), [(1., 0.), (1., 0.), (0., 0.)])
        self.assertEqual(len(temperatures), 3)
        self.assertGreater(temperatures[1], temperatures[0])  # heating accumulates through the history
        self.assertEqual(thermal._history, history)
        self.assertIs(thermal._hidden, hidden)
        self.assertEqual(thermal.next_step, 5)

    def test_rollout_requires_current_cutoff_and_warm_window(self):
        thermal = StubThermal()
        with self.assertRaises(ValueError):
            thermal_rollout(thermal, opening(step=6), [(0., 0.)])
        with self.assertRaises(ValueError):
            thermal_rollout(thermal, opening(), [(1., 1.)])
        thermal._history = thermal._history[:1]
        self.assertIsNone(thermal_rollout(thermal, opening(), [(0., 0.)]))

    def test_offset_applies_to_reported_temperatures_only(self):
        a = thermal_rollout(StubThermal(), opening(), [(1., 0.)] * 2)
        b = thermal_rollout(StubThermal(), opening(), [(1., 0.)] * 2, offset_c=.5)
        self.assertEqual([round(y - x, 9) for x, y in zip(a, b)], [.5, .5])


class ContinuationTest(unittest.TestCase):
    def test_hold_and_bounded_hvac_switches(self):
        first = HomeAction(.3, .5, 1.)
        sequences = continuations(first, 3, (0., .3, 1.))
        self.assertEqual(sequences[0], (first,) * 3)
        self.assertEqual(len(sequences), 3)  # the level equal to the first command is not duplicated
        for sequence in sequences[1:]:
            self.assertEqual(sequence[0], first)
            self.assertTrue(all(a.battery == .5 and a.ev == 1. for a in sequence))
        self.assertEqual(continuations(first, 1, (0.,)), [(first,)])

    def test_lexicographic_comparison_ignores_floating_noise(self):
        self.assertTrue(_better((0., 0., 1., 5.), (0., 0., 2., 1.)))
        self.assertFalse(_better((0., 1e-20, 1., 1.), (0., 0., 1., 1.)))
        self.assertTrue(_better((0., 1e-20, 1., 1.), (0., 0., 1., 2.)))

    def test_preconditions(self):
        expected = HorizonState(20., .5, .4)
        self.assertTrue(preconditions_hold(opening(temperature_c=20.4), expected,
                                           temperature_tolerance_c=.5, soc_tolerance=.05))
        self.assertFalse(preconditions_hold(opening(temperature_c=20.6), expected,
                                            temperature_tolerance_c=.5, soc_tolerance=.05))
        self.assertFalse(preconditions_hold(opening(battery_soc=.6), expected,
                                            temperature_tolerance_c=.5, soc_tolerance=.05))
        self.assertTrue(preconditions_hold(opening(ev_connected=False, ev_soc=0.), expected,
                                           temperature_tolerance_c=.5, soc_tolerance=.05))


class PlanStructureTest(unittest.TestCase):
    def test_committed_plan_is_forward_and_stops_on_failure(self):
        steps = tuple(Step(f's{i}', Operation.RESCHEDULE, f's{i + 1}' if i < 2 else Stop.VERIFY, Stop.REPLAN)
                      for i in range(3))
        plan = InterventionPlan('p', 'e', 1, 'ev', 10, 12, steps)
        for cutoff in (10, 11, 12):
            self.assertEqual(validate_structure(plan, episode_id='e', preference_version=1, evidence_id='ev',
                                                cutoff=cutoff), '')
        self.assertEqual(validate_structure(plan, episode_id='e', preference_version=1, evidence_id='ev',
                                            cutoff=13), 'invalid_plan_window')  # expired


@unittest.skipUnless(os.environ.get('HEMS_SLOW_TESTS'), 'set HEMS_SLOW_TESTS=1 for simulator episodes')
class ConditionalEpisodeTest(unittest.TestCase):
    def test_committed_steps_are_gated_and_safe(self):
        from hems_sim.experiments.home_runtime import run_home
        run = run_home(split='development', start=4344, transitions=32, seed=2022, scenario='healthy',
                       method='full_conditional', tariff='tou', ev_profile='varied')
        stats = run['plan_stats']
        self.assertGreater(stats['issued'], 0)
        self.assertGreater(stats['committed_steps'], 0)
        self.assertEqual(run['metrics']['physical_violation_intervals'], 0)
        self.assertEqual(run['metrics']['authority_violation_intervals'], 0)
        committed = [d for d in run['decisions'] if d.get('plan_step')]
        self.assertTrue(all(d['plan_step']['position'] >= 1 for d in committed))
        for decision in committed:  # a committed step never follows an unverified one
            previous = next(r for r in run['rows'] if r['local_step'] == decision['local_step'] - 1)
            self.assertEqual(previous['verification'], 'verified')
