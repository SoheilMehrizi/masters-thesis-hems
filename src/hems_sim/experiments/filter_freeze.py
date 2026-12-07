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


def load_filter_freeze(path=None):
    """The validated filter freeze manifest, or None when none exists."""
    path = path or FILTER_FREEZE_PATH
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise ValueError('Filter freeze manifest is not an approved frozen design')
    if load_freeze() is None:
        raise ValueError('The filter freeze needs a valid protocol freeze')
    if set(manifest['held_out']['seeds']) & set(USED_SEEDS):
        raise ValueError('Filter test seeds must be fresh')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise ValueError(f'Filter frozen file changed after the freeze: {relative}')
    return manifest


def filter_test_seeds():
    """Fresh test seeds unlocked by a valid filter freeze (empty without one)."""
    manifest = load_filter_freeze()
    return tuple(manifest['held_out']['seeds']) if manifest else ()
