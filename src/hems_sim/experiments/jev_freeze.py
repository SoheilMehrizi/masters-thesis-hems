"""P7.9 / H5 Jev freeze: the switch that unlocks the Jev fresh-seed test (researcher decision 2026-12-06).

The Jev combination test runs fresh seeds on the held-out test windows. Those seeds are not in
the approved split (stratified_split_v2 lists 2022 and 2023 only, and that file is frozen), so
they unlock only while BOTH hold:

* the P8 protocol freeze (protocol_freeze_v1) is valid (it unlocks the test windows at all);
* configs/simulation/jev_freeze_v1.json has status 'frozen', a recorded researcher approval,
  and every file under 'frozen_files' still has its recorded SHA-256 (CRLF normalised to LF).

Any mismatch raises instead of running with a changed design. The reference house only:
held-out test houses stay under the protocol freeze rules.
"""
import json

from ..paths import ROOT
from .protocol_freeze import file_digest, load_freeze

JEV_FREEZE_PATH = ROOT / 'configs/simulation/jev_freeze_v1.json'


def load_jev_freeze(path=None):
    """The validated Jev freeze manifest, or None when no Jev freeze exists."""
    path = path or JEV_FREEZE_PATH
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise ValueError('Jev freeze manifest is not an approved frozen design')
    if load_freeze() is None:
        raise ValueError('The Jev freeze needs a valid protocol freeze')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise ValueError(f'Jev frozen file changed after the freeze: {relative}')
    return manifest


def jev_test_seeds():
    """Fresh test seeds unlocked by a valid Jev freeze (empty without one)."""
    manifest = load_jev_freeze()
    return tuple(manifest['held_out']['seeds']) if manifest else ()
