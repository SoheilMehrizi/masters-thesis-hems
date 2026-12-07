"""Controller-side temperature state estimator (researcher instruction 2026-12-07), opt-in.

The controller otherwise plans from the raw indoor-temperature reading, so sensor noise and
plant-Twin bias go straight into the one-step planner, which aims at the comfort-band edge.
This filter replaces the planning temperature with a Kalman estimate:

    state      x = [T, b]        indoor temperature and a slowly drifting Twin bias
    process    T' = T + d + b + w_T,   b' = b + w_b
               d = Twin-predicted change for the dispatched action (0 if none was made)
    measure    z = T + v,  v ~ N(0, sensor_std_c^2 / n) for the mean of n readings

Adaptive sensor noise (adaptive_sensor=True): the controller receives two independent readings of the
indoor temperature (the observation and the settled-temperature meter). Their disagreement gives an
online estimate of the sensor variance, so with exact sensors the filter passes readings through and
with noisy ones it smooths, without being told the condition.

Outlier gating (abnormality removal): a reading whose innovation exceeds gate_sigma
standard deviations is not used for the update. After max_rejections consecutive rejections
the filter re-initialises on the reading, so a genuine step (a fault, a sensor-bias onset)
is followed after a short delay instead of being filtered away.

Uncertainty margin (margin_k > 0): the planner aims inside the comfort band by
min(margin_k * posterior std, margin_cap_c) on each side (a chance-constraint margin). With exact
sensors the posterior std is ~0, so the margin vanishes; with noisy sensors it grows with the noise.

Only the CONTROLLER's planning temperature and planning band change. Fault diagnosis, the safety gate's
evidence, scoring and verification keep the raw readings / true meters. No training data and
no knowledge of the noise condition are used: one fixed parameter set for every condition.
"""
from dataclasses import dataclass, field
from math import isfinite, sqrt

import numpy as np

FILTER_KEYS = ('sensor_std_c', 'process_std_c', 'bias', 'bias_std_c', 'gate_sigma', 'max_rejections',
               'bias_cap_c', 'adaptive_sensor', 'sensor_window', 'margin_k', 'margin_cap_c')
DEFAULTS = dict(sensor_std_c=.2, process_std_c=.15, bias=True, bias_std_c=.03, gate_sigma=3.,
                max_rejections=2, bias_cap_c=.5, adaptive_sensor=False, sensor_window=12,
                margin_k=0., margin_cap_c=.3)
SENSOR_FLOOR_C = .005  # numerical floor of the estimated sensor standard deviation


def validate_filter(config):
    if not isinstance(config, dict) or set(config) - set(FILTER_KEYS):
        raise ValueError('Invalid observation filter')
    config = dict(DEFAULTS, **config)
    numbers = ('sensor_std_c', 'process_std_c', 'bias_std_c', 'gate_sigma', 'bias_cap_c', 'margin_k', 'margin_cap_c')
    if (any(type(config[k]) not in (int, float) or not isfinite(config[k]) for k in numbers)
            or not 0 < config['sensor_std_c'] <= 2 or not 0 < config['process_std_c'] <= 2
            or not 0 <= config['bias_std_c'] <= .5 or not 1 <= config['gate_sigma'] <= 10
            or not 0 <= config['bias_cap_c'] <= 1 or type(config['bias']) is not bool
            or type(config['max_rejections']) is not int or not 0 <= config['max_rejections'] <= 10
            or not 0 <= config['margin_k'] <= 5 or not 0 <= config['margin_cap_c'] <= .5
            or type(config['adaptive_sensor']) is not bool
            or type(config['sensor_window']) is not int or not 1 <= config['sensor_window'] <= 48):
        raise ValueError('Invalid observation filter')
    return {k: (float(v) if k in numbers else v) for k, v in config.items()}


@dataclass
class TemperatureFilter:
    config: dict
    x: np.ndarray = None
    P: np.ndarray = None
    rejections: int = 0
    trace: list = field(default_factory=list)
    spreads: list = field(default_factory=list)

    def sensor_variance(self, readings=None):
        """Variance of ONE reading. Adaptive: estimated online from the disagreement of redundant
        readings of the same temperature (sample variance across sensors, averaged over the last
        sensor_window hours); otherwise the configured sensor_std_c."""
        cfg = self.config
        if cfg['adaptive_sensor'] and readings is not None and len(readings) > 1:
            self.spreads.append(float(np.var(readings, ddof=1)))
            self.spreads = self.spreads[-cfg['sensor_window']:]
        if cfg['adaptive_sensor'] and self.spreads:
            return max(float(np.mean(self.spreads)), SENSOR_FLOOR_C ** 2)
        return cfg['sensor_std_c'] ** 2

    def uncertainty(self):
        """Posterior standard deviation of the temperature estimate (deg C)."""
        return float(sqrt(max(self.P[0, 0], 0.))) if self.P is not None else 0.

    def start(self, reading, readings=None):
        r = self.sensor_variance(readings)
        self.x = np.array([float(reading), 0.])
        self.P = np.diag([r, (self.config['bias_std_c'] * 4) ** 2 if self.config['bias'] else 0.])
        return float(self.x[0])

    def step(self, reading, predicted_change=None, readings=None):
        """One hour: predict with the Twin's change for the dispatched action, then update.

        reading: the mean of `readings` (independent readings of the same temperature)."""
        cfg = self.config
        if self.x is None:
            return self.start(reading, readings)
        d = 0. if predicted_change is None or not isfinite(predicted_change) else float(predicted_change)
        q_t = cfg['process_std_c'] ** 2 * (1. if predicted_change is not None else 4.)
        if cfg['bias']:
            F = np.array([[1., 1.], [0., 1.]])
            Q = np.diag([q_t, cfg['bias_std_c'] ** 2])
        else:
            F = np.array([[1., 0.], [0., 0.]])
            Q = np.diag([q_t, 0.])
        x = F @ self.x + np.array([d, 0.])
        P = F @ self.P @ F.T + Q
        r = self.sensor_variance(readings) / max(1, len(readings or ()) or 1)
        innovation = float(reading) - x[0]
        s = P[0, 0] + r
        record = dict(reading=float(reading), prior=float(x[0]), innovation=innovation, s=float(sqrt(s)),
                      sensor_std=float(sqrt(r * max(1, len(readings or ()) or 1))))
        if abs(innovation) > cfg['gate_sigma'] * sqrt(s):
            self.rejections += 1
            if self.rejections > cfg['max_rejections']:  # persistent change: follow it
                estimate = self.start(reading)  # spreads already recorded this hour
                self.rejections = 0
                record.update(status='reinitialised', estimate=estimate, bias=0.)
                self.trace.append(record)
                return estimate
            self.x, self.P = x, P
            record.update(status='rejected', estimate=float(x[0]), bias=float(x[1]))
            self.trace.append(record)
            return float(x[0])
        self.rejections = 0
        K = P[:, 0] / s
        x = x + K * innovation
        P = P - np.outer(K, P[0, :])
        if cfg['bias']:
            x[1] = float(np.clip(x[1], -cfg['bias_cap_c'], cfg['bias_cap_c']))
        self.x, self.P = x, (P + P.T) / 2
        record.update(status='updated', estimate=float(x[0]), bias=float(x[1]))
        self.trace.append(record)
        return float(x[0])
