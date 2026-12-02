"""Versioned Operational Twin predictions and isolated candidate records."""

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from math import isfinite, sqrt
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from hems_sim.paths import ROOT
from .reference import ReferenceTwin, Snapshot


VERSION_PREFIX = 'alameda-operational-v1-'
DEFAULT_STORE = ROOT / 'outputs/twins/operational'
LIFECYCLE_FILE = 'lifecycle.sqlite3'


@dataclass(frozen=True)
class Parameters:
    thermal_offset_c: float = 0.0
    battery_transfer_efficiency_scale: float = 1.0

    def __post_init__(self):
        values = (self.thermal_offset_c, self.battery_transfer_efficiency_scale)
        if (not all(type(value) in (float, int) and isfinite(value) for value in values)
                or not 0 < self.battery_transfer_efficiency_scale <= 1):
            raise ValueError('Invalid Operational Twin parameters')


@dataclass(frozen=True)
class OperationalVersion:
    reference_model_id: str
    parent_id: str | None
    parameters: Parameters
    evidence_ids: tuple[str, ...]
    decision_step: int | None

    def __post_init__(self):
        if not isinstance(self.parameters, Parameters):
            raise ValueError('Expected typed Operational Twin parameters')
        if self.parent_id is not None and (
                type(self.decision_step) is not int or self.decision_step < 0 or not self.evidence_ids
                or len(set(self.evidence_ids)) != len(self.evidence_ids)
                or not all(isinstance(item, str) and item.strip() for item in self.evidence_ids)):
            raise ValueError('Candidate requires a decision step and distinct provenance references')

    def encoded(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

    @property
    def version_id(self):
        return VERSION_PREFIX + hashlib.sha256(self.encoded()).hexdigest()


@dataclass(frozen=True)
class OperationalSnapshot:
    version_id: str
    thermal: Snapshot


@dataclass(frozen=True)
class BatteryPrediction:
    status: str
    version_id: str
    energy_after_kwh: float | None
    transfer_efficiency: float | None


def battery_transfer(battery, energy_before_kwh, terminal_transfer_kwh, *, version_id, efficiency_scale=1.0):
    capacity = battery['capacity']
    rating = battery['nominal_power']
    minimum = capacity * (1 - battery['depth_of_discharge'])
    # A battery that starts below its depth-of-discharge floor (DoD < 1) may idle or
    # charge but not discharge. With DoD = 1 (reference house) the floor is 0 and
    # this branch never applies.
    below = isfinite(energy_before_kwh) and 0 <= energy_before_kwh < minimum
    if (not isfinite(energy_before_kwh) or not isfinite(terminal_transfer_kwh)
            or not (minimum <= energy_before_kwh <= capacity or below) or abs(terminal_transfer_kwh) > rating
            or (below and terminal_transfer_kwh < 0)):
        return BatteryPrediction('outside_nominal_limits', version_id, None, None)
    curve = np.asarray(battery['power_efficiency_curve']).T
    eta = sqrt(float(np.interp(abs(terminal_transfer_kwh) / rating, *curve))) * efficiency_scale
    delta = terminal_transfer_kwh * eta if terminal_transfer_kwh >= 0 else terminal_transfer_kwh / eta
    energy = energy_before_kwh + delta
    if not (minimum <= energy <= capacity or (below and energy_before_kwh <= energy <= capacity)):
        return BatteryPrediction('outside_nominal_limits', version_id, None, None)
    return BatteryPrediction('predicted', version_id, energy, eta)


class OperationalTwin:
    """Evaluate explicit candidates or use the authorized active version."""

    def __init__(self, candidate_directory=DEFAULT_STORE):
        self.__reference = ReferenceTwin()
        self.__nominal = OperationalVersion(self.__reference.model_id, None, Parameters(), (), None)
        self.__directory = Path(candidate_directory)
        self.__battery = self.__reference.nominal_parameters()['stationary_battery']

    @property
    def nominal_version(self):
        return self.__nominal

    def activation(self):
        """Read a durable active pointer without creating or modifying the registry."""
        path = self.__directory / LIFECYCLE_FILE
        if not path.is_file():
            return self.__nominal.version_id, 0, 0
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            row = db.execute('SELECT nominal_id, active_id, revision, step FROM activation WHERE singleton = 1').fetchone()
        if row is None or row[0] != self.__nominal.version_id:
            raise ValueError('Operational activation registry does not match the frozen model')
        return row[1:]

    @property
    def active_version(self):
        return self.version(self.activation()[0])

    def _candidate_path(self, version_id):
        if not isinstance(version_id, str) or not re.fullmatch(VERSION_PREFIX + '[0-9a-f]{64}', version_id):
            raise ValueError('Invalid Operational Twin version ID')
        return self.__directory / f'{version_id}.json'

    def version(self, version_id=None):
        if version_id is None:
            version_id = self.activation()[0]
        if version_id == self.__nominal.version_id:
            return self.__nominal
        path = self._candidate_path(version_id)
        raw = path.read_bytes()
        if VERSION_PREFIX + hashlib.sha256(raw).hexdigest() != version_id:
            raise ValueError('Operational Twin candidate digest mismatch')
        data = json.loads(raw)
        data['parameters'] = Parameters(**data['parameters'])
        data['evidence_ids'] = tuple(data['evidence_ids'])
        record = OperationalVersion(**data)
        if (record.parent_id is None or record.reference_model_id != self.__reference.model_id
                or record.version_id != version_id):
            raise ValueError('Invalid Operational Twin provenance')
        self._candidate_path(record.parent_id)
        return record

    def create_candidate(self, parameters, *, evidence_ids, decision_step, parent_id=None):
        parent = self.version(parent_id)
        if isinstance(evidence_ids, str):
            raise ValueError('Expected separate evidence references')
        record = OperationalVersion(self.__reference.model_id, parent.version_id, parameters,
                                    tuple(evidence_ids), decision_step)
        if parent.decision_step is not None and record.decision_step < parent.decision_step:
            raise ValueError('Candidate cannot predate its parent')
        path = self._candidate_path(record.version_id)
        if path.exists():
            return self.version(record.version_id)

        self.__directory.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=self.__directory, suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(record.encoded())
                stream.flush()
                os.fsync(stream.fileno())
            # Concurrent writers of the same digest produce identical bytes.
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return record

    def snapshot(self, decision_step, evidence, *, version_id=None):
        version_id = self._available_version(decision_step, version_id)
        record = self.version(version_id)
        if record.decision_step is not None and decision_step < record.decision_step:
            raise ValueError('Candidate was unavailable at the decision step')
        return OperationalSnapshot(record.version_id, self.__reference.snapshot(decision_step, evidence))

    def predict_temperature(self, snapshot, *, version_id=None):
        version_id = self._available_version(snapshot.thermal.decision_step, version_id)
        record = self.version(version_id)
        if snapshot.version_id != record.version_id:
            raise ValueError('Operational Twin snapshot/version mismatch')
        if record.decision_step is not None and snapshot.thermal.decision_step < record.decision_step:
            raise ValueError('Candidate was unavailable at the decision step')
        prediction = self.__reference.predict_temperature(snapshot.thermal)
        value = prediction.temperature_c
        if value is not None:
            value += record.parameters.thermal_offset_c
            if not isfinite(value):
                raise ValueError('Nonfinite Operational Twin temperature')
        return replace(prediction, model_id=record.version_id, temperature_c=value)

    def predict_battery(self, energy_before_kwh, terminal_transfer_kwh, *, decision_step, version_id=None):
        """Predict settled one-hour conversion. The caller supplies pre-transfer stored energy."""
        version_id = self._available_version(decision_step, version_id)
        record = self.version(version_id)
        if type(decision_step) is not int or decision_step < 0 or (
                record.decision_step is not None and decision_step < record.decision_step):
            raise ValueError('Invalid decision step or candidate unavailable')
        return battery_transfer(self.__battery, energy_before_kwh, terminal_transfer_kwh, version_id=record.version_id,
                                efficiency_scale=record.parameters.battery_transfer_efficiency_scale)

    def _available_version(self, step, version_id):
        if version_id is not None:
            return version_id
        active, _, activated_at = self.activation()
        if type(step) is not int or step < activated_at:
            raise ValueError('Active Operational Twin version was unavailable at the decision step')
        return active
