"""Versioned evidence for forecasts, Twin predictions and settled residuals."""

import hashlib
import json
from dataclasses import asdict, dataclass
from math import isfinite

from .reference import INDOOR
from .synchronization import OUTDOOR, Observation


TEMPERATURE_QUANTITIES = ('outdoor_temperature_c', 'indoor_temperature_c')


def digest(record):
    payload = json.dumps(asdict(record), sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class PredictionEvidence:
    episode_id: str
    episode_start: int
    producer: str
    producer_version: str
    inputs_sha256: str
    quantity: str
    unit: str
    issued_step: int
    captured_step: int
    target_step: int
    status: str
    value: float | None
    missing_inputs: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        if not self.episode_id or not self.episode_start <= self.issued_step <= self.captured_step <= self.target_step:
            raise ValueError('Invalid prediction provenance or times')
        if ((self.status == 'predicted' and (self.value is None or not isfinite(self.value)))
                or (self.status != 'predicted' and self.value is not None)):
            raise ValueError('Prediction status and value disagree')

    @property
    def evidence_id(self):
        return digest(self)


@dataclass(frozen=True)
class ResidualEvidence:
    prediction_id: str
    episode_id: str
    quantity: str
    unit: str
    target_step: int
    evaluated_step: int
    status: str
    observation: Observation | None = None
    observed_minus_predicted: float | None = None

    @property
    def evidence_id(self):
        return digest(self)


def capture_predictions(frame, reference, operational, *, forecast_version):
    """Record producer-specific outcomes from one synchronized episode boundary."""
    if not frame.episode_id or not isinstance(forecast_version, str) or not forecast_version.strip():
        raise ValueError('A stable episode and forecast producer version are required')
    step = frame.decision_step
    if (frame.reference != frame.operational.thermal or frame.reference.decision_step != step):
        raise ValueError('Twin snapshots must share the decision boundary and evidence')
    results = []
    for name, snapshot, prediction in (
        ('reference_twin', frame.reference, reference.predict_temperature(frame.reference)),
        ('operational_twin', frame.operational,
         operational.predict_temperature(frame.operational, version_id=frame.operational.version_id)),
    ):
        results.append(PredictionEvidence(
            frame.episode_id, frame.episode_start, name, prediction.model_id, digest(snapshot), 'indoor_temperature_c', '°C',
            step, step, prediction.controlled_step, prediction.status, prediction.temperature_c, prediction.missing))

    forecast = frame.forecast
    if forecast is not None:
        inputs = digest(forecast)
        for target, values in forecast.rows:
            for quantity, value in values:
                unit = '°C' if quantity == 'outdoor_temperature_c' else 'kWh'
                results.append(PredictionEvidence(
                    frame.episode_id, frame.episode_start, 'issued_forecast', forecast_version, inputs, quantity, unit,
                    forecast.issue_step, step, target, 'predicted', value))
    return tuple(results)


def measure_residual(prediction, frame):
    """Pair a prediction only with a later eligible observation of the same target."""
    step = frame.decision_step
    if (prediction.episode_id != frame.episode_id or prediction.episode_start != frame.episode_start
            or step < prediction.captured_step):
        raise ValueError('Residual requires the same episode at or after prediction capture')

    def result(status, sample=None, residual=None):
        return ResidualEvidence(prediction.evidence_id, prediction.episode_id, prediction.quantity, prediction.unit,
                                prediction.target_step, step, status, sample, residual)

    if prediction.status != 'predicted':
        return result('prediction_unavailable')
    if prediction.quantity not in TEMPERATURE_QUANTITIES:
        # The current public view carries no direct PV or fixed-load measurements.
        return result('observation_unsupported')
    indoor = prediction.quantity == 'indoor_temperature_c'
    if indoor and prediction.target_step < frame.episode_start + frame.thermal_lookback:
        return result('observation_unsupported')
    target = prediction.target_step + int(indoor)
    if step < target:
        return result('pending_observation')
    name = INDOOR if indoor else OUTDOOR
    eligible = [item for item in frame.history
                if item.channel == name and item.source_step == target and item.unit == prediction.unit
                and prediction.captured_step < item.available_at <= step]
    if not eligible:
        return result('missing_observation')
    observation = max(eligible, key=lambda item: item.available_at)
    value = observation.value - prediction.value
    return result('computed', observation, value)
