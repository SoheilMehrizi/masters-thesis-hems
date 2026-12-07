import unittest

import numpy as np

from hems_sim.simulation.observation_filter import TemperatureFilter, validate_filter


def run(readings, changes, **config):
    f = TemperatureFilter(validate_filter(config))
    out = [f.start(readings[0])]
    for z, d in zip(readings[1:], changes):
        out.append(f.step(z, d))
    return np.array(out), f


class ObservationFilterTest(unittest.TestCase):
    def test_reduces_gaussian_noise(self):
        rng = np.random.default_rng(0)
        truth = 22 + np.cumsum(rng.normal(0, .05, 200))
        readings = truth + rng.normal(0, .3, 200)
        changes = np.diff(truth)  # perfect Twin
        raw = np.std(readings[20:] - truth[20:])
        estimate, _ = run(readings, changes, sensor_std_c=.3, process_std_c=.05, bias=False)
        self.assertLess(np.std(estimate[20:] - truth[20:]), .4 * raw)
        estimate, _ = run(readings, changes, sensor_std_c=.3, process_std_c=.05, bias=True)
        self.assertLess(np.std(estimate[20:] - truth[20:]), .6 * raw)  # bias state costs some variance

    def test_learns_twin_bias(self):
        truth = 22 + .2 * np.arange(60)  # plant warms 0.2 C/h more than the Twin predicts
        estimate, f = run(truth, np.zeros(59), sensor_std_c=.1, process_std_c=.05, bias=True)
        assert abs(f.x[1] - .2) < .05 and abs(estimate[-1] - truth[-1]) < .2

    def test_rejects_spike_then_follows_persistent_step(self):
        readings = [22.] * 10 + [30.] + [22.] * 5 + [24.] * 6
        estimate, f = run(readings, [0.] * (len(readings) - 1), sensor_std_c=.1, process_std_c=.05,
                          gate_sigma=3., max_rejections=2)
        assert abs(estimate[10] - 22) < .1  # isolated spike removed
        assert abs(estimate[-1] - 24) < .2  # a genuine step (fault onset) is followed
        assert any(t['status'] == 'reinitialised' for t in f.trace)

    def test_adaptive_passes_exact_readings_and_smooths_noisy_ones(self):
        rng = np.random.default_rng(1)
        truth = 22 + np.cumsum(rng.normal(0, .3, 100))
        f = TemperatureFilter(validate_filter(dict(adaptive_sensor=True, process_std_c=.3)))
        f.start(truth[0], [truth[0], truth[0]])
        exact = [f.step(t, 0., readings=[t, t]) for t in truth[1:]]
        self.assertLess(np.max(np.abs(np.array(exact) - truth[1:])), .01)
        noisy = truth[:, None] + rng.normal(0, .3, (100, 2))
        f = TemperatureFilter(validate_filter(dict(adaptive_sensor=True, process_std_c=.3, bias=False)))
        f.start(noisy[0].mean(), list(noisy[0]))
        est = [f.step(z.mean(), float(d), readings=list(z)) for z, d in zip(noisy[1:], np.diff(truth))]
        self.assertLess(np.std(np.array(est[20:]) - truth[21:]), np.std(noisy[21:].mean(1) - truth[21:]))
        self.assertAlmostEqual(f.trace[-1]['sensor_std'], .3, delta=.15)

    def test_invalid_config(self):
        with self.assertRaises(ValueError):
            validate_filter(dict(sensor_std_c=0))
        with self.assertRaises(ValueError):
            validate_filter(dict(unknown=1))


if __name__ == '__main__':
    unittest.main()
