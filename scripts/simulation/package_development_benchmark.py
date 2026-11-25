"""Build and verify a reproducible, local P2 evidence bundle."""

import hashlib
import io
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from hems_sim.simulation.benchmark_records import EpisodeInput
from hems_sim.simulation.environment import ROOT
from build_benchmark_manifest import ARTIFACTS
from replay_benchmark_development import STEPS


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive(entries):
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as package:
        for name, data in sorted(entries.items()):
            package.writestr(ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), data,
                             compress_type=ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def main():
    manifest_path = 'reports/setup/benchmark_development_manifest.json'
    source_manifest = json.loads((ROOT / manifest_path).read_bytes())
    if set(source_manifest['artifacts_sha256']) != set(ARTIFACTS):
        raise ValueError('Evidence manifest differs from the package allowlist')
    records = {}
    for path, expected in source_manifest['artifacts_sha256'].items():
        data = (ROOT / path).read_bytes()
        if digest(data) != expected:
            raise ValueError(f'Stale development evidence: {path}')
        records[path] = data
    paths = [manifest_path, 'LICENSE', 'AGENTS.md', 'pyproject.toml', 'README.md',
             'agent/agent.md', 'configs/simulation/simulator.json',
             'environments/simulation/requirements.lock',
             'scripts/simulation/replay_benchmark_development.py',
             'scripts/simulation/package_development_benchmark.py',
             'docs/research/BENCHMARK_PACKAGE_README.md',
             'reports/setup/dataset_manifest.json', 'reports/setup/model_audit.json',
             'reports/setup/setup_validation.md',
             'reports/setup/p2_development_status.md', 'reports/setup/request_review.md',
             'reports/setup/cohort_witness_validation.md', 'reports/setup/benchmark_split_review.md']
    paths += [f'scripts/simulation/{name}' for name in STEPS]
    paths += [p.relative_to(ROOT).as_posix() for p in (ROOT/'src/hems_sim/simulation').glob('*.py')]
    paths += ['src/hems_sim/__init__.py', 'src/hems_sim/paths.py']
    records.update({path: (ROOT/path).read_bytes() for path in paths})
    member_hashes = {name: digest(data) for name, data in records.items()}
    records['PACKAGE_MANIFEST.json'] = json.dumps(dict(version=1, access='local evaluator only',
                                                       files_sha256=member_hashes), sort_keys=True).encode()
    packed = archive(records)
    assert packed == archive(records)
    with ZipFile(io.BytesIO(packed)) as built:
        assert built.testzip() is None and set(built.namelist()) == records.keys()
        assert {name: digest(built.read(name)) for name in member_hashes} == member_hashes
        assert not any(name.startswith(('vendor/', 'data/', 'outputs/')) for name in built.namelist())
    public_source = json.loads(records['reports/setup/benchmark_record_validation.json'])['public_record']
    EpisodeInput(**public_source)
    public_bytes = json.dumps(public_source, indent=2, allow_nan=False).encode()
    output = ROOT/'outputs/benchmark/p2-development-v1'
    output.mkdir(parents=True, exist_ok=True)
    private = output/'evaluator-package.zip'
    public = output/'controller-example.json'
    private.write_bytes(packed)
    public.write_bytes(public_bytes)
    assert digest(private.read_bytes()) == digest(packed) and digest(public.read_bytes()) == digest(public_bytes)
    scoring = json.loads(records['reports/setup/benchmark_scoring_validation.json'])
    evidence = dict(status='PASS', archive=str(private.relative_to(ROOT)), controller_example=str(public.relative_to(ROOT)),
                    archive_sha256=digest(packed), controller_example_sha256=digest(public_bytes),
                    checksummed_members=len(member_hashes), reproducible_zip_same_inputs=True,
                    replay_outcomes_sha256=scoring['replay_outcomes_sha256'])
    (ROOT/'reports/setup/benchmark_package_validation.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    print(f'PASS packaged {len(member_hashes)} checksummed files')


if __name__ == '__main__':
    main()
