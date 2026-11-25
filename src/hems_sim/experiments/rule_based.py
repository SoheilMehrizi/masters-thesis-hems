"""Execute the rule-based baseline on the audited single-home interface."""

import numpy as np

from hems_sim.controllers.rule_based import ACTION_NAMES, CHARGER, HVAC, METHOD_ID, decide
from hems_sim.simulation.benchmark_records import RunResult, observation_view
from hems_sim.simulation.environment import make_environment
from hems_sim.simulation.plan_delivery import ChargePlan, validate_charge
from hems_sim.simulation.preference_drift import contract_at


HVAC_WARMUP_STEPS = 14


def run_rule_based(config, episode_id, contract, event=None, *, allowed_actions=ACTION_NAMES,
                   omitted=(), before_step=None):
    """Run the policy against the plant and return the commands and evaluator trace."""
    start = config['simulation_start_time_step']
    end = config['simulation_end_time_step']
    allowed_actions = set(allowed_actions)
    env = make_environment(config)
    try:
        observations, _ = env.reset(seed=config['random_seed'])
        initial = np.asarray(observations, dtype=float).tolist()
        building, = env.buildings
        ev, = env.electric_vehicles
        charger, = building.electric_vehicle_chargers
        names, = env.action_names
        observation_names, = env.observation_names
        space, = env.action_space
        if set(names) != set(ACTION_NAMES):
            raise ValueError('Expected the audited custom scenario action layout')
        rows = []
        plan = []
        for step in range(start, end):
            local_step = step - start
            if building.power_outage:
                raise ValueError('Expected the audited grid-connected scenario')
            if before_step is not None:
                before_step(local_step, building, charger)
            active = contract_at(contract, event, step)
            public = observation_view(observation_names, observations[0], missing=omitted)
            available = allowed_actions - {HVAC} if local_step < HVAC_WARMUP_STEPS else allowed_actions
            commands = decide(step, public, active, allowed_actions=available)
            actions = [commands[name] for name in names]
            if (set(commands) != set(names)
                    or any(commands[name] != 0 for name in commands.keys() - available)
                    or not space.contains(np.asarray(actions, dtype=space.dtype))):
                raise ValueError(f'Invalid action at step {step}')

            connected = charger.connected_electric_vehicle is ev
            charge = ChargePlan(active['version'], step, step, commands[CHARGER])
            _, verdict = validate_charge(charge, step=step, preference_version=active['version'],
                                         plan_version=step, connected=connected)
            if verdict != 'accepted':
                raise ValueError(f'EV command rejected at step {step}: {verdict}')

            occupied = bool(building.energy_simulation.occupant_count[local_step] > 0)
            observations, _, done, truncated, _ = env.step([actions])
            if bool(done) != (step == end - 1) or truncated or not np.isfinite(observations).all():
                raise ValueError(f'Unexpected simulator transition at step {step}')
            ev_kwh = float(charger.electricity_consumption[local_step])
            ev_soc = float(ev.battery.soc[local_step]) if connected else None
            if not (0 <= ev_kwh <= charger.max_charging_power + 1e-5
                    and (0 <= ev_soc <= 1.000001 if connected else ev_kwh == 0)):
                raise ValueError(f'EV energy or SOC outside the audited limit at step {step}')
            plan.append(dict(step=step, preference_version=active['version'], commands=commands))
            rows.append(dict(step=step, observation=np.asarray(observations, dtype=float).tolist(),
                             occupied=occupied, connected=connected, ev_soc_after=ev_soc, ev_kwh=ev_kwh,
                             net_kwh=float(building.net_electricity_consumption[local_step]),
                             battery_kwh=float(building.electrical_storage.energy_balance[local_step])))
        result = RunResult(episode_id, METHOD_ID, 'completed', plan=tuple(plan))
        trace = dict(initial_observation=initial, observation_names=observation_names, rows=rows)
        return result, trace
    finally:
        env.close()
