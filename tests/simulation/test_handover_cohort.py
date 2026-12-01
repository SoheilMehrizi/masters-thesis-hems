"""Common violating-handover cohort: identical takeover state across methods, digest check,
and input validation."""
import os
import sys
import unittest

from hems_sim.paths import ROOT


class HandoverValidationTest(unittest.TestCase):
    def test_rejects_malformed_specification(self):
        from hems_sim.experiments.home_runtime import run_home
        for bad in (dict(step=10, actions=[], state_digest='x', source='t'),       # before onset
                    dict(step=20, actions=[{}] * 3, state_digest='x', source='t'),  # wrong prefix length
                    dict(step=20, actions=[{}] * 20, state_digest='x')):            # missing key
            with self.assertRaises(ValueError):
                run_home(method='full', handover=bad)


@unittest.skipUnless(os.environ.get('HEMS_SLOW_TESTS'), 'set HEMS_SLOW_TESTS=1 for simulator episodes')
class HandoverEpisodeTest(unittest.TestCase):
    def test_methods_take_over_from_the_certified_state(self):
        sys.path.insert(0, str(ROOT / 'scripts/simulation'))
        import build_handover_cohort as builder
        from hems_sim.experiments.home_runtime import run_home
        entry = builder.build((1104, 2022, 'heating_capacity_065'))
        self.assertEqual(entry['status'], 'violating_handover')
        handover = dict(step=entry['step'], actions=entry['actions'], state_digest=entry['state_digest'],
                        source='test')
        for method in ('full', 'diagnosis_free', 'rule_based'):
            run = run_home(start=1104, seed=2022, scenario='heating_capacity_065', method=method,
                           handover=handover, **builder.BASE)
            self.assertEqual(run['evaluator']['handover_step'], entry['step'])
            prefix = [d for d in run['decisions'] if d.get('handover_prefix')]
            self.assertTrue(all(d['local_step'] < entry['step'] for d in prefix))
        with self.assertRaises(RuntimeError):
            run_home(start=1104, seed=2022, scenario='heating_capacity_065', method='full',
                     handover=dict(handover, state_digest='0' * 64), **builder.BASE)
