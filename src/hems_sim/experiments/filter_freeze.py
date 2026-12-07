"""Kalman-filter held-out test freeze (researcher instruction 2026-12-07).

The filter test runs FRESH seeds on the held-out test windows (seeds never used by any earlier
held-out test: 2022/2023 belong to the campaign, 2024/2025 to the Jev, backbone and handler tests).
They unlock only while both hold:

* the P8 protocol freeze (protocol_freeze_v1) is valid (it unlocks the test windows at all);
* configs/simulation/filter_freeze_v1.json has status 'frozen', a recorded researcher approval, and
  every file under 'frozen_files' still has its recorded SHA-256 (CRLF normalised to LF).
"""
import json

from ..paths import ROOT
from .protocol_freeze import file_digest, load_freeze

FILTER_FREEZE_PATH = ROOT / 'configs/simulation/filter_freeze_v1.json'
USED_SEEDS = (2022, 2023, 2024, 2025)
# v2 (2026-12-07): confirmatory test of the filter + uncertainty margin, the arm that was
# exploratory in v1. v1 is complete (results committed); this module and home_runtime changed after
# it, so v1 no longer validates and its seeds 2026/2027 are closed. v2 needs seeds unused by v1 too.
FILTER_FREEZE_V2_PATH = ROOT / 'configs/simulation/filter_freeze_v2.json'
USED_SEEDS_V2 = USED_SEEDS + (2026, 2027)


def load_filter_freeze(path=None, used_seeds=None):
    """The validated filter freeze manifest, or None when none exists (v2 if present, else v1)."""
    if path is None:
        path, used_seeds = ((FILTER_FREEZE_V2_PATH, USED_SEEDS_V2) if FILTER_FREEZE_V2_PATH.exists()
                            else (FILTER_FREEZE_PATH, USED_SEEDS))
    used_seeds = USED_SEEDS if used_seeds is None else used_seeds
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise ValueError('Filter freeze manifest is not an approved frozen design')
    if load_freeze() is None:
        raise ValueError('The filter freeze needs a valid protocol freeze')
    if set(manifest['held_out']['seeds']) & set(used_seeds):
        raise ValueError('Filter test seeds must be fresh')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise ValueError(f'Filter frozen file changed after the freeze: {relative}')
    return manifest


def filter_test_seeds():
    """Fresh test seeds unlocked by a valid filter freeze (empty without one)."""
    manifest = load_filter_freeze()
    return tuple(manifest['held_out']['seeds']) if manifest else ()
