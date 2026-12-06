import json
import unittest
from unittest import mock

from hems_sim.experiments import jev_freeze
from hems_sim.experiments.home_runtime import _development_window
from hems_sim.paths import ROOT


class JevFreezeTests(unittest.TestCase):
    def manifest(self, folder, **changes):
        relative = 'configs/simulation/jev_gates_v1.json'
        from hems_sim.experiments.protocol_freeze import file_digest
        data = dict(freeze_id='jev_freeze_test', status='frozen', approval=dict(reviewer='researcher'),
                    held_out=dict(seeds=[2024, 2025]), frozen_files={relative: file_digest(relative)})
        data.update(changes)
        path = folder / 'jev_freeze.json'
        path.write_text(json.dumps(data))
        return path

    def test_absent_freeze_unlocks_nothing(self):
        with mock.patch.object(jev_freeze, 'JEV_FREEZE_PATH', ROOT / 'configs/simulation/absent.json'):
            self.assertEqual(jev_freeze.jev_test_seeds(), ())
            with self.assertRaises(ValueError):
                _development_window('test', 1224, 32, 2024)

    def test_valid_freeze_unlocks_fresh_seeds(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = self.manifest(Path(folder))
            with mock.patch.object(jev_freeze, 'JEV_FREEZE_PATH', path):
                self.assertEqual(jev_freeze.jev_test_seeds(), (2024, 2025))
                self.assertIsInstance(_development_window('test', 1224, 32, 2024), str)
                with self.assertRaises(ValueError):  # development windows never take fresh seeds
                    _development_window('development', 984, 32, 2024)
                with self.assertRaises(ValueError):
                    _development_window('test', 1224, 32, 2026)

    def test_changed_file_or_unapproved_manifest_raises(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = self.manifest(Path(folder), frozen_files={'configs/simulation/jev_gates_v1.json': '0' * 64})
            with mock.patch.object(jev_freeze, 'JEV_FREEZE_PATH', path), self.assertRaises(ValueError):
                jev_freeze.jev_test_seeds()
            path = self.manifest(Path(folder), approval={})
            with mock.patch.object(jev_freeze, 'JEV_FREEZE_PATH', path), self.assertRaises(ValueError):
                jev_freeze.jev_test_seeds()


if __name__ == '__main__':
    unittest.main()
