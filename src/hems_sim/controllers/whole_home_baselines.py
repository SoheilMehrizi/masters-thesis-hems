"""Whole-home adapters of the two supplementary reference controllers (approved 2026-12-04).

Both papers cover only part of the home, so each adapter keeps its paper's mechanism for
the devices the paper controls and fills the remaining devices with the project's v1
rules (stated in every run record):

* El Makroum, Zwickl-Bernhard and Kranzl (2026), Results in Engineering 29, 109857:
  orchestrator + EV specialist choosing the lowest-tariff contiguous charging window
  before the deadline (earliest start on ties), full power with a fractional final hour,
  re-validated against the latest measured EV energy every hour (author repository's EV
  specialist; P3.5 adaptation). HVAC: v1 thermostat rules; battery idle (not in the paper).
* LA-UPAHEM, Du, Luo, Hu, Zhou and Wen (2026), Applied Energy 415, 127976: SAC actor
  for HVAC and stationary battery trained with LLM-generated reward weights and state
  feature (Algorithm 1: generation, analysis, search, actor warm start). When the
  resident's comfort band changes, the actor adapted to the new band is used (the paper
  re-runs Algorithm 1 for a new preference; here that adaptation is done offline
  beforehand by scripts/simulation/train_la_upahem_home.py). EV: v1 charging rule (the
  paper has no EV).
"""
from math import ceil


def makroum_ev_command(*, local, ev_connected, ev_energy_kwh, target_kwh, deadline_local, ev_kw, efficiency,
                       hour_prices):
    """EV command in [0, 1] for this hour from the specialist's lowest-cost contiguous window.

    hour_prices[k] is the declared price of local hour local + k."""
    if not ev_connected or deadline_local is None or local >= deadline_local:
        return 0., None
    need = max(0., target_kwh - ev_energy_kwh) / efficiency
    if need <= 1e-9:
        return 0., None
    duration = ceil(need / ev_kw - 1e-9)
    powers = (ev_kw,) * (duration - 1) + (min(ev_kw, need - (duration - 1) * ev_kw),)
    hours_left = deadline_local - local
    if duration > hours_left:  # infeasible window: charge at full power now (the specialist cannot commit)
        return 1., dict(start=local, duration=duration, feasible=False)
    windows = []
    for offset in range(hours_left - duration + 1):
        cost = sum(hour_prices[offset + i] * powers[i] for i in range(duration))
        windows.append((cost, offset))
    cost, offset = min(windows)  # lowest tariff cost, earliest start on ties
    command = powers[0] / ev_kw if offset == 0 else 0.
    return command, dict(start=local + offset, duration=duration, tariff_cost=cost, feasible=True)


def load_upahem_actor(path, seed=2022, steps=32):
    """Rebuild a trained LA-UPAHEM SAC actor saved by train_la_upahem_home.py."""
    import torch
    from hems_sim.controllers.upahem import Candidate
    from hems_sim.experiments.upahem import FittedPolicy, make_agent
    saved = torch.load(path, weights_only=False)
    agent = make_agent(seed, steps)
    agent.policy_net[0].load_state_dict(saved['policy_state'])
    for name, value in saved['normalization'].items():
        setattr(agent, name, value)
    return FittedPolicy(Candidate(**saved['candidate']), tuple(saved['band']), agent), saved


def upahem_command(policy, *, temperature_c, outdoor_c, battery_soc, price, band, battery_kwh, battery_kw):
    """(hvac, battery) from the actor, with the same guards as experiments.upahem.run_episode."""
    import numpy as np
    from hems_sim.controllers.rule_based import OUTDOOR, TEMPERATURE
    public = {TEMPERATURE: temperature_c, OUTDOOR: outdoor_c}
    state = [[temperature_c, outdoor_c, battery_soc, price, policy.candidate.state_feature(public, policy.band)]]
    (heat, storage), = policy.agent.predict(state, deterministic=True)
    if not all(np.isfinite(v) and -1 <= v <= 1 for v in (heat, storage)):
        raise ValueError('Policy action outside approved range')
    storage = min(max(0.0, 1 - battery_soc) * battery_kwh / battery_kw, storage)
    storage = max(-battery_soc * battery_kwh * 0.8 / battery_kw, storage)
    if (temperature_c <= band[0] and heat < 0) or (temperature_c >= band[1] and heat > 0):
        heat = 0.0
    return float(heat), float(storage)
