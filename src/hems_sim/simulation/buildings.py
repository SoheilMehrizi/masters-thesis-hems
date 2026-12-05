"""Multi-building context (researcher decisions 2026-12-02).

`building_context(None)` or the reference house id returns the unchanged single-house
setup (configs/simulation/simulator.json, reference_twin_v1.json, calibrated configs),
so every earlier receipt stays reproducible. Any other house must be listed in
configs/simulation/building_set_v1.json; its package under data/buildings/<id>/ is
hash-checked, and its calibrated parameters come from
configs/simulation/buildings/<id>.calibration.json (per-house re-fit on that house's
fit/calibration windows; absent until fitted).

Held-out test houses are locked: no run of any kind is allowed on them until the
protocol freeze explicitly unlocks them.
"""
import hashlib
import json
from functools import lru_cache

from ..paths import ROOT

REFERENCE_BUILDING = 'resstock-amy2018-2021-release-1-102040'
BUILDING_SET = ROOT / 'configs/simulation/building_set_v1.json'


def test_access_enabled():
    """Held-out houses unlock only under a valid protocol freeze (experiments.protocol_freeze)."""
    from ..experiments import protocol_freeze
    return protocol_freeze.test_access_enabled()


@lru_cache(maxsize=None)
def building_set():
    return json.loads(BUILDING_SET.read_text(encoding='utf-8'))


def house(building):
    houses = {h['building']: h for h in building_set()['houses']}
    if building not in houses:
        raise ValueError(f'House is not in {BUILDING_SET.name}: {building}')
    return houses[building]


def verify_package(manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    folder = manifest_path.parent
    for name, expected in manifest['files'].items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected['sha256']:
            raise ValueError(f'Building package changed: {folder.name}/{name}')


def building_context(building=None):
    """Return dict(building, role, climate, config_overrides, twin_manifest, calibration)."""
    if building in (None, REFERENCE_BUILDING):
        return dict(building=REFERENCE_BUILDING, role='development', climate='mild (CA)', config_overrides={},
                    twin_manifest=None, calibration=None)
    entry = house(building)
    if entry['role'] == 'test' and not test_access_enabled():
        raise ValueError('Held-out test house is locked until the protocol freeze')
    twin_manifest = ROOT / 'configs/simulation/buildings' / f'{building}.json'
    reference = json.loads(twin_manifest.read_text(encoding='utf-8'))
    calibration_path = ROOT / 'configs/simulation/buildings' / f'{building}.calibration.json'
    calibration = json.loads(calibration_path.read_text(encoding='utf-8')) if calibration_path.exists() else None
    overrides = dict(building_id=building, schema_path=reference['schema'], thermal_schema_path=reference['schema'],
                     package_manifest=reference['package_manifest'])
    return dict(building=building, role=entry['role'], climate=entry['climate'], config_overrides=overrides,
                twin_manifest=twin_manifest, calibration=calibration)
