"""Common-state counterfactual replay on the plant (P8.14).

CityLearn environments cannot be deep-copied (LSTM state holds non-leaf torch
tensors), but the simulator is deterministic. A branch is therefore rebuilt by
replaying the recorded action prefix from reset with the same fault injection,
then applying an alternative action and a frozen continuation. Every branch
shares the exogenous realization of the original run. Evaluated on the plant,
never on the ranking Twin (METRICS_PROTOCOL, "Intervention outcomes").

Loss over the replay horizon is the approved lexicographic vector
(EV shortfall kWh, comfort °C·h, cost); no scalar weights are invented.
Regret is reported per component of the lexicographic difference.
"""
from dataclasses import dataclass

import numpy as np

from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.controllers.rule_based import CHARGER, HVAC, STORAGE
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home

NAMES = {'hvac': HVAC, 'battery': STORAGE, 'ev': CHARGER}


@dataclass(frozen=True)
class Branch:
    loss: tuple            # (EV shortfall kWh, comfort °C·h, cost) over the horizon
    supported: bool        # False if the plant rejected or terminated the branch


def replay_branch(*, start, seed, transitions, recipe, onset_step, prefix, alternative, continuation, horizon,
                  contract, tariff_price, nominal_ev_capacity):
    """Replay prefix (local 0..k-1), apply alternative at k, continuation for k+1..k+horizon-1."""
    from hems_sim.experiments.home_runtime import declared_price  # evaluator-side price lookup
    env = make_environment(dict(configuration(), simulation_start_time_step=start,
                                simulation_end_time_step=start + transitions + 1, random_seed=seed))
    try:
        observations, _ = env.reset(seed=seed)
        building, = env.buildings
        charger, = building.electric_vehicle_chargers
        k = len(prefix)
        plan = list(prefix) + [alternative] + list(continuation[:max(0, horizon - 1)])
        shortfall = comfort = cost = 0.
        for local, action in enumerate(plan):
            if local == onset_step:
                for mechanism, factor in recipe:
                    inject(building, charger, mechanism, factor, local)
            hour = observation_view(env.observation_names[0], observations[0])['hour']
            price = declared_price(tariff_price, hour)
            command = [float(action[{v: key for key, v in NAMES.items()}[name]]) for name in env.action_names[0]]
            if not env.action_space[0].contains(np.asarray(command, dtype=env.action_space[0].dtype)):
                return Branch((np.inf, np.inf, np.inf), False)
            observations, _, done, truncated, _ = env.step([command])
            if done or truncated:
                return Branch((np.inf, np.inf, np.inf), False)
            if local < k:
                continue
            settled = observe_home(env, observations, start=start)
            meters = dict(settled.meters)
            comfort += contract.comfort_loss(meters['settled_temperature_c'])
            cost += max(meters['grid_kwh'], 0.) * price
            if local + 1 in contract.ev_deadlines and 'ev_end_soc' in meters:
                shortfall += max(0., (contract.ev_target_soc - meters['ev_end_soc']) * nominal_ev_capacity)
        return Branch((shortfall, comfort, cost), True)
    finally:
        env.close()


def lexicographic_regret(selected, best):
    """Componentwise difference at the first component where selected and best differ."""
    for index, (a, b) in enumerate(zip(selected, best)):
        if abs(a - b) > 1e-9:
            return index, a - b
    return None, 0.


def meets_requirements(loss, tolerance_kwh=1e-6, tolerance_dh=1e-6):
    return loss[0] <= tolerance_kwh and loss[1] <= tolerance_dh


def contract_from_record(record):
    return HomeContract(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in record.items()})
