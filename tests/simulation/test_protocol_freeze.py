"""P8.1 protocol freeze: held-out access is granted only by a valid, unmodified freeze."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hems_sim.experiments import protocol_freeze
from hems_sim.experiments.home_runtime import _development_window
from hems_sim.paths import ROOT

SPLIT = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
TEST_START = SPLIT['physical_group_starts']['test'][0]


def write_manifest(folder, **changes):
    manifest = dict(freeze_id='unit-test', status='frozen', approval=dict(reviewer='researcher', date='2026-12-05'),
                    frozen_files={'configs/simulation/stratified_split_v2.json':
                                  protocol_freeze.file_digest('configs/simulation/stratified_split_v2.json')})
    manifest.update(changes)
    path = Path(folder) / 'freeze.json'
    path.write_text(json.dumps(manifest), encoding='utf-8')
    return path


class ProtocolFreezeTests(unittest.TestCase):
    def test_no_manifest_keeps_test_locked(self):
        with mock.patch.object(protocol_freeze, 'FREEZE_PATH', ROOT / 'no-freeze.json'):
            self.assertFalse(protocol_freeze.test_access_enabled())
            with self.assertRaises(ValueError):
                _development_window('test', TEST_START, 32, 2022)

    def test_valid_manifest_unlocks_only_test_windows(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(protocol_freeze, 'FREEZE_PATH', write_manifest(folder)):
            self.assertTrue(protocol_freeze.test_access_enabled())
            self.assertTrue(_development_window('test', TEST_START, 32, 2022))
            for bad in ((TEST_START + 1, 32, 2022), (TEST_START, 32, 1999), (TEST_START, 99, 2022)):
                with self.assertRaises(ValueError):
                    _development_window('test', *bad)
            self.assertTrue(_development_window('development', 4344, 32, 2022))

    def test_unapproved_or_tampered_manifest_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            for changes in (dict(status='draft'), dict(approval={}),
                            dict(frozen_files={'configs/simulation/stratified_split_v2.json': '0' * 64})):
                with mock.patch.object(protocol_freeze, 'FREEZE_PATH', write_manifest(folder, **changes)):
                    with self.assertRaises(ValueError):
                        protocol_freeze.test_access_enabled()
                    with self.assertRaises(ValueError):
                        _development_window('test', TEST_START, 32, 2022)


if __name__ == '__main__':
    unittest.main()
