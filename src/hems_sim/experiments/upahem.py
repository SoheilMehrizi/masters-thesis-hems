"""CityLearn SAC training using public observations and guarded dispatch."""

import hashlib
import random
from dataclasses import dataclass
from time import perf_counter
from types import SimpleNamespace

import numpy as np
import torch
from citylearn.agents.sac import SAC
from citylearn.base import EpisodeTracker
from gymnasium.spaces import Box

from hems_sim.controllers.rule_based import CHARGER, HVAC, OUTDOOR, STORAGE, TEMPERATURE, decide
from hems_sim.controllers.upahem import Candidate
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.environment import make_environment


WARMUP = 14
BATTERY_KWH = 9.9
BATTERY_KW = 1.61


@dataclass(frozen=True)
class FittedPolicy:
    candidate: Candidate
    band: tuple[float, float]
    agent: SAC

    def actor_digest(self):
        return hashlib.sha256(b''.join(t.detach().cpu().numpy().tobytes()
                                      for t in self.agent.policy_net[0].state_dict().values())).hexdigest()


def make_agent(seed, steps):
    # Expose the policy's tensor interface to SAC without passing plant handles.
    view = SimpleNamespace(
        observation_names=[['indoor', 'outdoor', 'storage_soc', 'tariff', 'derived']],
        observation_space=[Box(np.array([-80, -80, 0, 0, -160], dtype=np.float32),
                               np.array([80, 80, 1, 1, 160], dtype=np.float32))],
        action_names=[[HVAC, STORAGE]], action_space=[Box(-1.0, 1.0, shape=(2,), dtype=np.float32, seed=seed)],
        seconds_per_time_step=3600, time_step_ratio=1, random_seed=seed, time_steps=steps + 1,
        episode_tracker=EpisodeTracker(0, steps), central_agent=True, get_metadata=lambda: {'buildings': [{}]},
    )
    view.unwrapped = view
    return SAC(view, hidden_dimension=[32, 32], batch_size=16, update_per_time_step=1,
               standardize_start_time_step=16, end_exploration_time_step=16,
               replay_buffer_capacity=2048, action_scaling_coefficienct=1.0)


def run_episode(config, start, steps, seed, policy, *, training, active_band=None, diagnose_hvac=False,
                thermostat_fallback=False, battery_kwh=BATTERY_KWH, battery_kw=BATTERY_KW):
    # battery_kwh / battery_kw: the house's own battery (multi-building, 2026-12-04); defaults = Alameda.
    candidate, feature_band, agent = policy.candidate, policy.band, policy.agent
    band = feature_band if active_band is None else active_band
    if training and thermostat_fallback:
        raise ValueError('Thermostat fallback is a separate evaluation variant')
    contract = dict(occupied_band_c=band, temperature_target_c=sum(band) / 2,
                    ev_target_soc=0.0, ev_departure_step=start + steps)
    env = make_environment(dict(config, simulation_start_time_step=start,
                                simulation_end_time_step=start + steps, random_seed=seed))
    try:
        assert env.seconds_per_time_step == 3600
        obs, _ = env.reset(seed=seed)
        agent.reset()
        building, = env.buildings
        names, = env.action_names
        channels, = env.observation_names
        space, = env.action_space

        def state(values):
            public = observation_view(channels, values[0])
            price = 0.35 if 16 <= int(public['hour']) % 24 < 21 else 0.18
            return [[public[TEMPERATURE], public[OUTDOOR], public['electrical_storage_soc'],
                     price, candidate.state_feature(public, feature_band)]]

        cost_total, degree_hours, violations = 0.0, 0.0, 0
        hvac_counts = dict(control_intervals=0, below_band=0, above_band=0, requested_heat=0,
                           requested_cooling=0, blocked_direction=0, executed_heat=0, executed_cooling=0,
                           thermostat_fallback=0)
        for local in range(steps):
            current = state(obs)
            temp, outdoor, soc, price, _ = current[0]
            assert not building.power_outage and 0 <= soc <= 1.000001
            if local < WARMUP:
                heat, storage = 0.0, 0.0
            else:
                (heat, storage), = agent.predict(current, deterministic=not training)
                if not all(np.isfinite(v) and -1 <= v <= 1 for v in (heat, storage)):
                    raise ValueError('Policy action outside approved range')
                # Bound charging by visible headroom and discharging by a
                # conservative fraction of the stored energy.
                storage = min(max(0.0, 1 - soc) * battery_kwh / battery_kw, storage)
                storage = max(-soc * battery_kwh * 0.8 / battery_kw, storage)
                blocked = (temp <= band[0] and heat < 0) or (temp >= band[1] and heat > 0)
                if diagnose_hvac:
                    hvac_counts['control_intervals'] += 1
                    hvac_counts['below_band'] += temp < band[0]
                    hvac_counts['above_band'] += temp > band[1]
                    hvac_counts['requested_heat'] += int(heat > 0)
                    hvac_counts['requested_cooling'] += int(heat < 0)
                    hvac_counts['blocked_direction'] += int(blocked)
                if blocked:
                    heat = 0.0
                if thermostat_fallback and heat == 0.0 and not band[0] <= temp <= band[1]:
                    heat = decide(start + local, {TEMPERATURE: temp, OUTDOOR: outdoor},
                                  contract, allowed_actions=(HVAC,))[HVAC]
                    hvac_counts['thermostat_fallback'] += int(heat != 0)
            commands = {HVAC: heat, STORAGE: storage, CHARGER: 0.0}
            actions = np.asarray([commands[name] for name in names], dtype=space.dtype)
            assert space.contains(actions)
            obs, _, done, truncated, _ = env.step([actions.tolist()])
            assert not truncated and bool(done) == (local == steps - 1)
            if diagnose_hvac and local >= WARMUP:
                hvac_counts['executed_heat'] += bool(building.heating_device.electricity_consumption[local] > 1e-6)
                hvac_counts['executed_cooling'] += bool(building.cooling_device.electricity_consumption[local] > 1e-6)
            assert abs(float(building.electrical_storage.energy_balance[local])) <= battery_kw + 1e-5
            cost = price * max(0.0, float(building.net_electricity_consumption[local]))
            violation = max(band[0] - temp, temp - band[1], 0.0)
            if training and local >= WARMUP:
                agent.update(current, [[float(heat), float(storage)]], [candidate.reward(cost, violation)],
                             state(obs), done, truncated)
            cost_total += cost
            degree_hours += violation
            violations += violation > 0
        metrics = dict(import_cost=cost_total, comfort_violation_intervals=violations, comfort_degree_hours=degree_hours,
                       meets_calibration_band=violations == 0)
        if diagnose_hvac:
            metrics['hvac_diagnostics'] = hvac_counts
        return metrics
    finally:
        env.close()


def train_and_evaluate(config, fit_start, calibration_start, steps, seed, candidate, band, warm_start,
                       *, fit_episodes=1):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    np.random.seed(seed)
    random.seed(seed)
    agent = make_agent(seed, steps)
    if warm_start is not None:
        agent.policy_net[0].load_state_dict(warm_start.agent.policy_net[0].state_dict())

    policy = FittedPolicy(candidate, band, agent)
    before = policy.actor_digest()
    started = perf_counter()
    for _ in range(fit_episodes):
        run_episode(config, fit_start, steps, seed, policy, training=True)
    fit_seconds = perf_counter() - started
    trained = policy.actor_digest()
    assert agent.normalized[0] and before != trained
    metrics = run_episode(config, calibration_start, steps, seed, policy, training=False)
    assert policy.actor_digest() == trained
    metrics.update(initial_actor_sha256=before, trained_actor_sha256=trained, fit_seconds=fit_seconds)
    return metrics, policy
