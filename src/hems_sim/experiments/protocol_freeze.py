"""P8.1 / P8.13 protocol freeze: the only switch that unlocks held-out evaluation.

Held-out test windows (stratified_split_v2 'test') and the three held-out test houses
(building_set_v1 role 'test') may be executed only while a valid freeze manifest exists:

* configs/simulation/protocol_freeze_v1.json with status 'frozen' and a recorded
  researcher approval;
* every file listed under 'frozen_files' still has its recorded SHA-256 (the
  configurations, cohort rules and analysis plan cannot change after the freeze).

Any mismatch raises instead of silently running with a changed protocol. Without the
manifest the test split and test houses stay locked exactly as before.
"""
from hashlib import sha256
import json

from ..paths import ROOT

FREEZE_PATH = ROOT / 'configs/simulation/protocol_freeze_v1.json'
CRLF, LF = bytes((13, 10)), bytes((10,))


def file_digest(relative):
    """SHA-256 of the file with CRLF normalised to LF (a Git checkout may convert line endings)."""
    return sha256((ROOT / relative).read_bytes().replace(CRLF, LF)).hexdigest()


def load_freeze(path=None):
    """The validated freeze manifest, or None when no freeze exists."""
    path = path or FREEZE_PATH
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'frozen' or not (manifest.get('approval') or {}).get('reviewer'):
        raise ValueError('Protocol freeze manifest is not an approved frozen protocol')
    for relative, expected in manifest['frozen_files'].items():
        if file_digest(relative) != expected:
            raise ValueError(f'Frozen protocol file changed after the freeze: {relative}')
    return manifest


def test_access_enabled():
    """True only under a valid, approved, unmodified protocol freeze."""
    return load_freeze() is not None
