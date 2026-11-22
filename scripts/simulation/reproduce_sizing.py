"""Replay unmodified recovered sizing scripts in a new, isolated directory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from hems_sim.simulation.environment import ROOT, configuration, load_schema


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    config = configuration()
    # Verify all recovered payload hashes before using the original scripts.
    load_schema(config, thermal=True)
    source = ROOT / config['citylearn_source']
    head = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    if head != config['expected_commit']:
        raise ValueError('Unexpected CityLearn commit')
    if subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip():
        raise ValueError('Modified CityLearn source')
    manifest = json.loads((ROOT / 'data/recovered/manifest.json').read_text())
    for name, metadata in manifest['files'].items():
        if sha(source / name) != metadata['sha256']:
            raise ValueError(f'Original dataset changed: {name}')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = ROOT / 'outputs/sizing' / stamp
    output.mkdir(parents=True)
    recovered = ROOT / 'data/recovered'
    for name in ['probe.py', 'freeze_sizing.py']:
        (output / name).write_bytes((recovered / name).read_bytes())
    env = dict(os.environ, PYTHONPATH=str(ROOT / '.tools/sizing'), CITYLEARN_OFFLINE='1')
    version = subprocess.check_output(
        [sys.executable, '-c', 'import importlib.metadata; print(importlib.metadata.version("NREL-PySAM"))'],
        env=env, text=True).strip()
    if version != '7.1.1.post1':
        raise ValueError(f'Unexpected PySAM version: {version}')
    run = subprocess.run([sys.executable, str(output / 'freeze_sizing.py'), str(source)],
                         env=env, capture_output=True, text=True)
    (output / 'stdout.txt').write_text(run.stdout, encoding='utf-8')
    (output / 'stderr.txt').write_text(run.stderr, encoding='utf-8')
    if run.returncode:
        raise RuntimeError(f'Sizing failed: {output / "stderr.txt"}\n{run.stderr}')
    reference = recovered / 'frozen_alameda'
    generated = output / 'frozen_alameda'
    expected = json.loads((reference / 'schema.json').read_text())
    actual = json.loads((generated / 'schema.json').read_text())
    bid = config['building_id']
    checks = []
    for device in ['cooling_device', 'heating_device', 'dhw_device', 'electrical_storage', 'pv']:
        for field, value in expected['buildings'][bid][device]['attributes'].items():
            observed = actual['buildings'][bid][device]['attributes'][field]
            matches = observed == value
            checks.append(dict(device=device, field=field, expected=value, actual=observed,
                               status='PASS' if matches else 'FAIL'))
    a = pd.read_csv(reference / 'building_with_sized_pv.csv')
    b = pd.read_csv(generated / 'building_with_sized_pv.csv')
    solar_delta = np.abs(a.solar_generation.to_numpy() - b.solar_generation.to_numpy())
    profile_matches = a.equals(b)
    checks.append(dict(check='complete_annual_building_data', rows=len(b),
                       status='PASS' if profile_matches and len(b) == 8760 else 'FAIL',
                       pv_max_absolute_difference=float(solar_delta.max())))
    # Confirm replay left the original recovered artifacts intact.
    load_schema(config, thermal=True)
    result = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(),
                  citylearn_commit=head, sizing_seed=actual['random_seed'],
                  python=sys.version, output_directory=str(output),
                  dependency='NREL-PySAM==7.1.1.post1', checks=checks,
                  source_data_hashes={name: metadata['sha256'] for name, metadata in manifest['files'].items()},
                  script_hashes={n: sha(output / n) for n in ['probe.py', 'freeze_sizing.py']},
                  reference_schema_sha256=sha(reference / 'schema.json'),
                  generated_schema_sha256=sha(generated / 'schema.json'),
                  note='Schemas have different root paths; device attributes compared exactly. UUIDs are not ratings.')
    report = ROOT / 'reports/setup/annual_sizing_reproduction.json'
    report.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(f'{sum(c["status"] == "PASS" for c in checks)}/{len(checks)} comparisons passed; {report}')
    return all(c['status'] == 'PASS' for c in checks)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
