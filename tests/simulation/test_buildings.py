"""Multi-building context (2026-12-02): reference house unchanged, held-out houses
locked, package tampering detected, battery depth-of-discharge floor rule."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from hems_sim.paths import ROOT
from hems_sim.simulation.buildings import REFERENCE_BUILDING, building_context, building_set, verify_package
from hems_sim.twins.operational import battery_transfer


class BuildingContextTest(unittest.TestCase):
    def test_reference_house_is_the_unchanged_default(self):
        for building in (None, REFERENCE_BUILDING):
            context = building_context(building)
            self.assertEqual(context['config_overrides'], {})
            self.assertIsNone(context['twin_manifest'])

    def test_set_has_three_climates_and_locked_test_houses(self):
        houses = building_set()['houses']
        self.assertEqual(len(houses), 13)
        tests = [h for h in houses if h['role'] == 'test']
        self.assertEqual(sorted(h['climate'] for h in tests),
                         ['cooling-dominated (TX)', 'heating-dominated (VT)', 'mild (CA)'])
        from unittest import mock
        from hems_sim.paths import ROOT as _root
        with mock.patch('hems_sim.experiments.protocol_freeze.FREEZE_PATH', _root / 'no-freeze.json'):
            for house in tests:  # locked without a valid protocol freeze
                with self.assertRaises(ValueError):
                    building_context(house['building'])

    def test_unknown_house_refused(self):
        with self.assertRaises(ValueError):
            building_context('resstock-not-a-house')

    def test_package_tampering_detected(self):
        house = next(h for h in building_set()['houses'] if h['role'] == 'development'
                     and h['building'] != REFERENCE_BUILDING)
        source = ROOT / 'data/buildings' / house['building']
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / source.name
            shutil.copytree(source, copy)
            verify_package(copy / 'manifest.json')
            with open(copy / 'ev_schedule.csv', 'a', encoding='utf-8') as handle:
                handle.write('\n')
            with self.assertRaises(ValueError):
                verify_package(copy / 'manifest.json')

    def test_packages_keep_hems_scope(self):
        for house in building_set()['houses']:
            if house['building'] == REFERENCE_BUILDING:
                continue
            schema = json.loads((ROOT / 'data/buildings' / house['building'] / 'schema.json').read_text())
            spec = schema['buildings'][house['building']]
            self.assertIn('dhw_storage', spec['inactive_actions'])
            text = json.dumps(schema)
            self.assertNotIn('"autosize": true', text)


class BatteryFloorTest(unittest.TestCase):
    battery = dict(capacity=10., nominal_power=2., depth_of_discharge=.9, efficiency=.95,
                   power_efficiency_curve=[[0., 1.], [.9, 1.], [.95, 1.]])

    def test_below_floor_may_idle_or_charge_not_discharge(self):
        self.assertEqual(battery_transfer(self.battery, 0., 0., version_id='v').status, 'predicted')
        self.assertEqual(battery_transfer(self.battery, 0., 1., version_id='v').status, 'predicted')
        self.assertEqual(battery_transfer(self.battery, .5, -.1, version_id='v').status, 'outside_nominal_limits')

    def test_reference_floor_unchanged(self):
        full = dict(self.battery, depth_of_discharge=1.)
        self.assertEqual(battery_transfer(full, 0., -.1, version_id='v').status, 'outside_nominal_limits')
        self.assertEqual(battery_transfer(full, 5., -1., version_id='v').status, 'predicted')
