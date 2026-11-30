"""Receding multi-device plans, persisted restarts and lost-ack reconciliation."""
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.execution_log import ExecutionLog
from hems_sim.controllers.home_execution import HomeDispatchRequest, execute, verify
from hems_sim.controllers.home_contracts import HomeContract
from hems_sim.controllers.home_planning import thermal_actions
from hems_sim.controllers.intervention import InterventionPlan, Step, Operation, Stop
from hems_sim.controllers.rule_based import HVAC, STORAGE, CHARGER
from hems_sim.diagnosis.joint_filter import digest
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.home_observations import observe_home
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.recurrent import RecurrentThermalTwin
from hems_sim.twins.home import HomeAction, HomeHypothesis, HomeTwin


def run(start, seed, *, lost_ack=False, revoked=False):
    config = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    if start not in config['physical_group_starts']['development'] or seed not in config['seeds']:
        raise ValueError('Only approved non-test development assignments are enabled')
    env = make_environment(dict(configuration(), simulation_start_time_step=start, simulation_end_time_step=start + 33))
    try:
        observations, _ = env.reset(seed=seed)
        thermal = RecurrentThermalTwin(ReferenceTwin(), start)
        twin, contract = HomeTwin(thermal), HomeContract(ev_deadlines=(31,))
        opening = observe_home(env, observations, start=start)
        episode = f'staged-{start}-{seed}'
        rows, attempts, replans = [], [], 0

        def step(action):
            nonlocal observations
            native = {HVAC: action.hvac, STORAGE: action.battery, CHARGER: action.ev}
            command = [native[name] for name in env.action_names[0]]
            assert env.action_space[0].contains(np.asarray(command, dtype=env.action_space[0].dtype))
            observations, _, terminated, truncated, _ = env.step([command])
            assert not terminated and not truncated

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'execution.sqlite'
            active_plan = None
            for local in range(32):
                options = thermal_actions(twin, opening, contract, HomeHypothesis()) if local >= 14 else {}
                hvac = min(options, key=lambda action: (abs(options[action] - 23.), abs(action))) if options else 0.
                target = contract.ev_target_soc * twin.nominal['ev_battery']['capacity']
                energy = opening.ev_soc * twin.nominal['ev_battery']['capacity']
                ev = min(.5, max(0., target - energy) / (.85 * twin.nominal['ev_charger']['max_charging_power'])) if opening.ev_connected else 0.
                action = HomeAction(hvac, .05 if local % 2 == 0 or local < 14 else -.05, ev if local >= 17 else 0.)
                if local < 17:
                    step(action)
                    settled = observe_home(env, observations, start=start)
                    thermal.assimilate(opening, settled)
                    opening = settled
                    continue
                if active_plan is None:
                    evidence = digest(opening)
                    active_plan = InterventionPlan(f'plan-{local}', episode, contract.version, evidence,
                        opening.step, opening.step + 1, (
                            Step('first', Operation.RESCHEDULE, 'second', Stop.REPLAN),
                            Step('second', Operation.RESCHEDULE, Stop.REPLAN, Stop.ESCALATE)))
                    replans += 1
                minimum = energy + max(0., target - energy) / max(1, 31 - local)
                if local >= 31:
                    minimum = energy
                request = HomeDispatchRequest(episode, active_plan.evidence_id, start, opening, contract, action,
                                              HomeHypothesis(), opening.step, 0., 0., minimum)
                log = ExecutionLog(path)  # Reopen durable state at every step.
                before = env.time_step
                def deliver(key, command):
                    attempts.append(asdict(key))
                    step(command)
                    if lost_ack and local == 17:
                        raise TimeoutError('Acknowledgement lost after execution')
                    return 'accepted'
                authority = frozenset() if revoked else frozenset({'hvac', 'battery', 'ev'})
                status, key = execute(log, active_plan, request, twin, allowed_actions=authority, deliver=deliver)
                if revoked:
                    assert status == 'authority_denied' and env.time_step == before and not attempts
                    return dict(status='contained_revocation', start=start, seed=seed, dispatches=0)
                if lost_ack and local == 17:
                    assert status == 'reconciliation_required' and env.time_step == before + 1
                    assert execute(ExecutionLog(path), active_plan, request, twin, allowed_actions=authority, deliver=deliver)[0] == 'reconciliation_required'
                    assert len(attempts) == 1
                    # Trusted isolated actuator receipt has this exact dispatch
                    # ID and an advanced environment boundary. Do not infer an
                    # acknowledgement from a coincidental state improvement.
                    assert attempts[-1] == asdict(key)
                    log.acknowledge(key, 'accepted')
                else:
                    assert status == 'accepted', status
                settled = observe_home(env, observations, start=start)
                result = verify(log, key, request, settled)
                assert result == 'verified', (local, result, settled)
                predicted = twin.predict(opening, action, HomeHypothesis(), pv_kwh=0., load_kwh=0.)
                rows.append(dict(local_step=local, action=asdict(action), verified=result,
                                 observed_temperature_c=settled.temperature_c,
                                 thermal_error_c=predicted.temperature_c - settled.temperature_c,
                                 ev_end_soc=dict(settled.meters).get('ev_end_soc'),
                                 source_step=settled.meter_source_step, available_at=settled.step))
                if key.step_id == 'second':
                    assert execute(ExecutionLog(path), active_plan, request, twin, allowed_actions=authority, deliver=deliver)[0] == 'replan'
                    active_plan = None
                thermal.assimilate(opening, settled)
                opening = settled
            assert len(attempts) == len(rows) == 15
            assert len({(row['episode_id'], row['plan_id'], row['step_id']) for row in attempts}) == len(attempts)
            deadline = next(row for row in rows if row['local_step'] == 30)
            assert deadline['ev_end_soc'] >= contract.ev_target_soc - 1e-5
            return dict(status='PASS', start=start, seed=seed, lost_ack=lost_ack, verified_intervals=len(rows),
                        replans=replans, dispatches=len(attempts), rows=rows,
                        prediction_scope='one interval at a time; fresh observed state before every stage')
    finally:
        env.close()


def main():
    config = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    runs = []
    for start in config['physical_group_starts']['development']:
        for seed in config['seeds']:
            runs.append(run(start, seed))
        print('PASS staged window', start, flush=True)
    runs.append(run(4344, 2022, lost_ack=True))
    runs.append(run(4344, 2022, revoked=True))
    report = dict(status='PASS', held_out_used=False, scope='nominal multi-device staged execution with observed replanning',
                  runs=runs, limitations=['No open-loop thermal guarantee', 'No calibrated online diagnosis claim',
                                         'Restart reopens dispatch records; simulator state remains in the trusted test actor'])
    (ROOT / 'reports/setup/staged_home_execution_validation.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print('PASS', len(runs), 'staged/reconciliation/revocation cases')


if __name__ == '__main__':
    main()
