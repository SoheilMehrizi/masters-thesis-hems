"""Frozen standalone reference model for the nominal Alameda home."""

import hashlib
import io
import json
from dataclasses import dataclass
from math import isfinite

import torch
from citylearn.dynamics import LSTMDynamics

from hems_sim.paths import ROOT


INDOOR = 'indoor_dry_bulb_temperature'
MANIFEST = ROOT / 'configs/simulation/reference_twin_v1.json'


def _verified_bytes(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Frozen Reference Twin artifact hash mismatch: {path.name}')
    return data


@dataclass(frozen=True)
class Evidence:
    channel: str
    step: int
    available_at: int
    value: float
    source: str
    kind: str = 'measurement'

    def __post_init__(self):
        if (type(self.step) is not int or type(self.available_at) is not int or self.step < 0
                or self.available_at < 0 or not self.source
                or self.kind not in ('measurement', 'declared', 'estimate') or not isfinite(self.value)):
            raise ValueError('Invalid Reference Twin evidence')
        if self.kind == 'measurement' and self.available_at < self.step:
            raise ValueError('Measurement cannot arrive before its source step')


@dataclass(frozen=True)
class Snapshot:
    decision_step: int
    model_id: str
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class TemperaturePrediction:
    status: str
    controlled_step: int
    model_id: str
    temperature_c: float | None
    missing: tuple[tuple[str, int], ...] = ()


class ReferenceTwin:
    """Own an inference-only network and nominal parameters without a plant handle."""

    def __init__(self, manifest=None):
        # manifest: a house's reference-Twin manifest (multi-building); default = reference house.
        manifest_bytes = (manifest or MANIFEST).read_bytes()
        manifest = json.loads(manifest_bytes)
        schema_path = ROOT / manifest['schema']
        schema = json.loads(_verified_bytes(schema_path, manifest['schema_sha256']))
        if schema['seconds_per_time_step'] != 3600:
            raise ValueError('Expected one-hour nominal reference')
        building = schema['buildings'][manifest['building_id']]
        spec = dict(building['dynamics']['attributes'])
        weights_path = schema_path.with_name(spec.pop('filename'))
        weights = _verified_bytes(weights_path, manifest['weights_sha256'])
        # Constructing a Torch module ordinarily advances the caller's RNG.
        with torch.random.fork_rng(devices=[]):
            self.__network = LSTMDynamics(filepath=weights_path, **spec)
        state = torch.load(io.BytesIO(weights), map_location='cpu', weights_only=True)
        self.__network.load_state_dict(state.get('model_state_dict', state))
        self.__network.eval().requires_grad_(False)
        self.__names = tuple(spec['input_observation_names'])
        self.__lower = tuple(spec['input_normalization_minimum'])
        self.__upper = tuple(spec['input_normalization_maximum'])
        self.__lookback = spec['lookback']
        self.__version = manifest['version']
        self.__model_id = f"{self.__version}:{hashlib.sha256(manifest_bytes).hexdigest()}"
        self.__nominal = json.dumps({
            'hvac_heating': building['heating_device']['attributes'],
            'hvac_cooling': building['cooling_device']['attributes'],
            'stationary_battery': building['electrical_storage']['attributes'],
            'pv': building['pv']['attributes'],
            'ev_charger': building['chargers'][manifest['charger']]['attributes'],
            'ev_battery': schema['electric_vehicles_def'][manifest['ev_definition']]['battery']['attributes'],
        }, sort_keys=True, allow_nan=False)

    @property
    def model_id(self):
        return self.__model_id

    @property
    def lookback(self):
        return self.__lookback

    @property
    def feature_names(self):
        return self.__names

    def nominal_parameters(self):
        """Return an independent copy of the versioned nominal equipment parameters."""
        return json.loads(self.__nominal)

    def recurrent_window(self, rows, hidden=None):
        """Evaluate an explicit physical-unit window using caller-owned recurrent state.

        This primitive has no plant handle. The observation adapter must bind the
        window to eligible measurements; hidden state is reconstructed locally,
        never imported from CityLearn. The returned tensors do not alias inputs.
        """
        if len(rows) != self.lookback or any(len(row) != len(self.__names) for row in rows):
            raise ValueError('Expected one complete recurrent input window')
        if not all(isfinite(value) for row in rows for value in row):
            raise ValueError('Nonfinite recurrent input')
        values = [[(value - low) / (high - low)
                   for value, low, high in zip(row, self.__lower, self.__upper, strict=True)] for row in rows]
        state = self.__network.init_hidden(1) if hidden is None else tuple(item.detach().clone() for item in hidden)
        with torch.no_grad():
            prediction, following = self.__network(torch.tensor([values], dtype=torch.float32), state)
        index = self.__names.index(INDOOR)
        temperature = prediction.item() * (self.__upper[index] - self.__lower[index]) + self.__lower[index]
        return temperature, tuple(item.detach().clone() for item in following)

    def snapshot(self, decision_step, evidence):
        """Select the latest eligible revision of each required history sample."""
        if type(decision_step) is not int or decision_step < 0:
            raise ValueError('Invalid Reference Twin decision step')
        chosen, revisions = {}, {}
        for item in evidence:
            if not isinstance(item, Evidence):
                raise ValueError('Expected typed Reference Twin evidence')
            if item.available_at > decision_step or item.step > decision_step:
                continue
            if item.channel not in self.__names:
                raise ValueError(f'Unsupported Reference Twin channel: {item.channel}')
            if item.step < decision_step - self.lookback:
                continue
            key = (item.channel, item.step)
            revision = (*key, item.available_at)
            if revision in revisions and revisions[revision] != item:
                raise ValueError('Conflicting evidence at the same availability time')
            revisions[revision] = item
            prior = chosen.get(key)
            if prior is None or item.available_at > prior.available_at:
                chosen[key] = item
        return Snapshot(decision_step, self.model_id, tuple(chosen[key] for key in sorted(chosen)))

    def predict_temperature(self, snapshot):
        """Evaluate one isolated LSTM window from a zero recurrent initialization."""
        if snapshot.model_id != self.model_id or snapshot != self.snapshot(snapshot.decision_step, snapshot.evidence):
            raise ValueError('Invalid or stale Reference Twin snapshot')
        step = snapshot.decision_step
        if step < self.lookback:
            return TemperaturePrediction('insufficient_history', step, self.model_id, None)
        records = {(item.channel, item.step): item.value for item in snapshot.evidence}
        keys = [[(name, step - self.lookback + offset + (name != INDOOR)) for name in self.__names]
                for offset in range(self.lookback)]
        missing = tuple(key for row in keys for key in row if key not in records)
        if missing:
            return TemperaturePrediction('missing_evidence', step, self.model_id, None, missing)

        values = [[(records[key] - low) / (high - low)
                   for key, low, high in zip(row, self.__lower, self.__upper, strict=True)] for row in keys]
        matrix = torch.tensor([values], dtype=torch.float32)
        if not torch.isfinite(matrix).all():
            raise ValueError('Nonfinite normalized model inputs')
        with torch.inference_mode():
            normalized, _ = self.__network(matrix, self.__network.init_hidden(1))
            index = self.__names.index(INDOOR)
            temperature = (normalized * (self.__upper[index] - self.__lower[index]) + self.__lower[index]).item()
        if not isfinite(temperature):
            raise ValueError('Nonfinite Reference Twin temperature')
        return TemperaturePrediction('predicted', step, self.model_id, temperature)
