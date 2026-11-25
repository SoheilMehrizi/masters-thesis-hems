"""Check relocation invariants and compatibility without running authoring tools."""
from pathlib import Path
import hashlib
import json
import sys
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from hems_sim.paths import ROOT, SIMULATION_CONFIG

sys.path.insert(0, str(ROOT / 'agent/lib'))
from preview_server import make_server


class StructureTests(unittest.TestCase):
    def test_legacy_imports_and_configuration(self):
        from hems_sim.environment import configuration as old_configuration
        from hems_sim.simulation.environment import configuration
        from hems_sim.experiments import run_experiment
        from hems_sim.experiments.runs import run_experiment as canonical_run
        from hems_sim.validation import validate
        from hems_sim.validation.setup import validate as canonical_validate
        self.assertIs(old_configuration, configuration)
        self.assertIs(run_experiment, canonical_run)
        self.assertIs(validate, canonical_validate)
        self.assertEqual(configuration('configs/simulator.json'), configuration(SIMULATION_CONFIG))

    def test_retained_sources_binaries_and_environment_definitions(self):
        manifest = json.loads((ROOT / 'reports/structure/migration_manifest.json').read_text(encoding='utf-8'))
        operations = sorted(manifest['operations'], key=lambda item: len(item['from']), reverse=True)
        def destination(name):
            for operation in operations:
                if name == operation['from'] or name.startswith(operation['from'] + '/'):
                    return operation['to'] + name[len(operation['from']):]
            return name
        checked = 0
        for old, record in manifest['before_files'].items():
            protected = (old.startswith('reports/literature/analyses/')
                         or old.endswith(('.docx', '.pdf', '.png', '.jpg', '.svg'))
                         or old in ('configs/simulator.json', 'requirements.lock',
                                    'requirements-ui.lock', 'requirements-ui.in', 'agent/requirements.txt'))
            if protected:
                path = ROOT / destination(old)
                self.assertTrue(path.is_file(), path)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), record['sha256'], old)
                checked += 1
        self.assertGreater(checked, 900)

    def test_backlog_and_published_metadata(self):
        import re
        page = (ROOT / 'docs/site/backlog.html').read_text(encoding='utf-8')
        phases = json.loads(re.search(r'const phases=(.*);', page).group(1))
        tasks = {t['id']: t for phase in phases for t in phase['tasks']}
        backlog = (ROOT / 'docs/planning/PROJECT_BACKLOG.md').read_text(encoding='utf-8')
        expected = re.findall(r'^- \[([ x])\] (P\d+\.\d+) (.+)$', backlog, re.M)
        self.assertEqual(len(tasks), len(expected))
        self.assertEqual({key: entry['done'] for key, entry in tasks.items()},
                         {key: checked == 'x' for checked, key, _ in expected})
        self.assertIn('hems-research-backlog-v1', page)
        for source, published in [
            ('research/literature/inventory.json', 'docs/site/literature/inventory.json'),
            ('research/literature/manifests/figure-views.json', 'docs/site/literature/figure-views.json')]:
            self.assertEqual((ROOT / source).read_bytes(), (ROOT / published).read_bytes())

    def test_legacy_preview_routes_and_report_boundary(self):
        server = make_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            for old, expected in [
                ('/HEMS_Research_Landing_Final_Title_Updated.html', '/site/index.html'),
                ('/PROJECT_BACKLOG.html?lang=fa', '/site/backlog.html?lang=fa'),
                ('/literature/article-03.html', '/site/literature/article-03.html'),
                ('/literature/inventory.json', '/site/literature/inventory.json'),
                ('/EVALUATION_SPECIFICATION.md', '/research/EVALUATION_SPECIFICATION.md')]:
                with urlopen(Request(base + old, method='HEAD'), timeout=10) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.url, base + expected)
            with urlopen(base + '/reports/setup_validation.md', timeout=10) as response:
                self.assertIn(b'Setup validation', response.read())
            with urlopen(base + '/site/index.html', timeout=10) as response:
                landing = response.read().decode('utf-8')
                workflow = landing.split('<section id="experiments">', 1)[1].split('</section>', 1)[0]
                self.assertEqual(workflow.count('<li>'), 12)
                self.assertIn('Run a dashboard experiment', workflow)
                self.assertIn('آزمایش را در داشبورد اجرا کنید', workflow)
                self.assertIn('http://127.0.0.1:8510/dashboard/', workflow)
                self.assertIn(r'.\.venv\Scripts\python.exe scripts/simulation/validate_setup.py', workflow)
                self.assertIn('../../agent/USER_MANUAL.md', workflow)
            with urlopen(base + '/agent/USER_MANUAL.md', timeout=10) as response:
                self.assertIn(b'HEMS project user manual', response.read())
            with self.assertRaises(HTTPError) as denied:
                urlopen(base + '/reports/%2e%2e/agent/agent.md', timeout=10)
            self.assertEqual(denied.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == '__main__':
    unittest.main()
