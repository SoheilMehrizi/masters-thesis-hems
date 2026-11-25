"""Execute the same authorized EV intervention on independent simulator copies."""

from dataclasses import asdict, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

import numpy as np

from hems_sim.controllers.agent_workflow import CandidateSet, Snapshot, coordinate, usage_summary
from hems_sim.controllers.direct_llm import ModelReply
from hems_sim.controllers.execution_log import DispatchId, ExecutionLog, resume_schedule, verify_interval
from hems_sim.controllers.intervention import InterventionPlan, Operation, Step, Stop
from hems_sim.controllers.mpc import Interval, Model, Request, solve
from hems_sim.controllers.rule_based import CHARGER, CONNECTED, EV_SOC, OUTDOOR, TEMPERATURE
from hems_sim.controllers.runtime_services import RuntimeServices
from hems_sim.controllers.twin_evaluation import TwinCandidate
from hems_sim.diagnosis.dependent_inference import ContextModel, DependentInference, JointParameters
from hems_sim.diagnosis.disposition import DecisionPolicy
from hems_sim.diagnosis.graph_metadata import load_graph
from hems_sim.diagnosis.joint_filter import JointState, StateSpace
from hems_sim.experiments.runs import SIMULATION_RUN_LOCK
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.residuals import measure_residual
from hems_sim.twins.rollout import HypotheticalPlan, PlanStep
from hems_sim.twins.synchronization import TwinSynchronizer


def run_ev_coordination(topology, *, condition='none', call_budget=5, ev_gain_kwh=.5, variant='core', model_provider=None):
    """Run a fixed, independently reset and authorized development fixture."""
    with SIMULATION_RUN_LOCK:
        return _run_ev_coordination(topology, condition=condition, call_budget=call_budget,
                                    ev_gain_kwh=ev_gain_kwh, variant=variant, model_provider=model_provider)


def _run_ev_coordination(topology, *, condition, call_budget, ev_gain_kwh, variant, model_provider):
    if variant not in ('core', 'single_action') or (variant == 'single_action' and condition == 'disagree'):
        raise ValueError('Unsupported EV fixture variant and condition')
    if type(ev_gain_kwh) not in (int, float) or not .1 <= ev_gain_kwh <= 1:
        raise ValueError('EV fixture gain must be between 0.1 and 1 kWh')
    if condition not in ('none', 'timeout', 'malformed', 'disagree', 'revoked', 'missing',
                          'no_delivery', 'lost_acknowledgement', 'stale_evidence', 'invalid_schedule',
                          'diagnostic_abstention'):
        raise ValueError('Unknown development fixture condition')
    cutoff = 17
    episode = f'ev-coordination-{uuid4().hex}'
    config = dict(configuration(), simulation_start_time_step=0, simulation_end_time_step=19)
    env = make_environment(config)
    trace = dict(mode='live_citylearn_ev' if model_provider else 'scripted_citylearn_ev',
                 episode_id=episode, topology=topology.value, condition=condition,
                 observed_recovery=None, delivery_attempts=0, confirmed_ev_gain_kwh=ev_gain_kwh, variant=variant)
    try:
        observations, _ = env.reset(seed=config['random_seed'])
        names, = env.action_names
        channels, = env.observation_names
        space, = env.action_space
        history = {0: observations[0]}
        for step in range(cutoff):
            observations, _, done, truncated, _ = env.step([[0.0] * len(names)])
            if done or truncated:
                raise RuntimeError('Episode ended before intervention')
            history[step + 1] = observations[0]
        public = observation_view(channels, observations[0])
        reference = ReferenceTwin()
        with TemporaryDirectory() as directory:
            operational = OperationalTwin(Path(directory) / 'models')
            sync = TwinSynchronizer(reference, operational, start_step=0, end_step=19, episode_id=episode)
            frame = sync.sync(controller_view(cutoff, channels, history, [], ViewPolicy(14)))
            services = RuntimeServices(frame, reference, operational, 1)
            predictions = services.predictions('no-forecast-fixture')
            evidence_id = services.evidence_id
            snapshot = Snapshot(cutoff, 1, tuple(public.items()), (evidence_id,))
            trace.update(opening=public, opening_step=cutoff, evidence_id=evidence_id,
                         predictions=[asdict(item) for item in predictions],
                         energy_estimates={device: asdict(estimate) if estimate is not None else None
                                           for device, estimate in (('battery', frame.battery), ('ev', frame.ev))},
                         observations=[{'step': step, 'readings': observation_view(channels, values)}
                                       for step, values in history.items()],
                         diagnosis=None)
            if public[CONNECTED] != 1 or frame.ev is None:
                return trace | {'status': 'fallback', 'reason': 'ev_unavailable'}
            interventions = ('charge',) if variant == 'single_action' else ('charge', 'hold')
            candidates = CandidateSet(('replan', 'diagnose', 'fallback'), ('query_belief', 'abstain'), interventions)

            def provider(role):
                def respond(_prompt, body):
                    request = json.loads(body)
                    point = request['point']
                    if condition == 'timeout' and point == 'D5':
                        raise TimeoutError
                    if condition == 'malformed' and point == 'D5':
                        return ModelReply('invalid', 'scripted')
                    # No diagnostic evidence is available in this branch.
                    # A known, confirmed EV target can use routine replanning.
                    choice = {'D1': 'replan', 'D2': 'abstain', 'D5': 'charge'}[point]
                    if condition == 'diagnostic_abstention':
                        choice = {'D1': 'diagnose', 'D2': 'query_belief', 'D5': 'charge'}[point]
                    if condition == 'disagree' and role == 'intervention':
                        choice = 'hold'
                    return ModelReply(json.dumps(dict(request_id=request['request_id'], choice=choice)), 'scripted')
                return respond

            providers = {role: model_provider if model_provider is not None else provider(role)
                         for role in ('coordinator', 'diagnosis', 'intervention')}
            if condition == 'missing':
                providers.clear()

            def evidence_tool(choice):
                if choice != 'query_belief':
                    raise ValueError('Unsupported fixture tool')
                space = StateSpace(load_graph().sha256, (JointState('nominal'), JointState('other', unmodeled=True)))
                context = ContextModel('routine-no-probe', (((0, 1),), ((1, 1),)))
                model = DependentInference(JointParameters('routine-unfitted-v1', space, (.5, .5), (context,)))
                state = model.initialize(episode_id=episode, start_step=cutoff, context_id=context.context_id)
                policy = DecisionPolicy('routine-unfitted-v1', model.parameter_id, frozenset(), .59, .1)
                disposition = services.diagnosis(model, state, policy)
                trace['diagnosis'] = asdict(disposition)
                return disposition

            decision = coordinate(topology, snapshot, candidates, providers, call_budget=call_budget,
                                  diagnostic_tool=evidence_tool)
            trace['coordination'] = asdict(decision)
            trace['model_calls'] = len(decision.events)
            accounting = dict(call_budget=call_budget, diagnostic_calls=int(trace['diagnosis'] is not None),
                              twin_calls=1)
            trace['usage'] = usage_summary(decision, **accounting)
            if decision.proposal_id != 'charge':
                return trace | {'status': 'fallback', 'reason': decision.reason}

            # EV delivery is planned by MPC. This Twin branch checks the
            # stationary battery held at zero transfer and records support.
            hypothetical = HypotheticalPlan(cutoff, 1, 'no-forecast-fixture', 'stationary battery idle',
                                             (PlanStep(cutoff),))
            branches = services.rollout((TwinCandidate('stationary-idle', hypothetical, requires_battery=True),),
                                        (('nominal', frame.operational.version_id),))
            trace['twin_branches'] = [asdict(item) for item in branches]
            model = Model('citylearn-ev-development-v1', .9, 1, 1, 3, 3, 2, 8, .9, .9, 7.2, 40, .85)
            opening_energy = frame.ev.energy_kwh
            request = Request(cutoff, 1, 'isolated-ev-fixture', cutoff, model, public[TEMPERATURE], 0,
                              opening_energy, (Interval(cutoff, public[OUTDOOR], 0, 0, .18,
                                                        hvac_allowed=False, battery_allowed=False,
                                                        ev_connected=True),),
                              (None, None), cutoff + 1, opening_energy + ev_gain_kwh)
            plan = InterventionPlan('confirmed-ev', episode, 1, evidence_id, cutoff, cutoff,
                                    (Step('schedule', Operation.RESCHEDULE, Stop.VERIFY, Stop.REPLAN),))
            history_log = ExecutionLog(Path(directory) / 'dispatch.sqlite')
            started = monotonic()
            schedule = solve(request)
            if condition == 'invalid_schedule':
                schedule = replace(schedule, rows=())
            trace['solver_seconds'] = monotonic() - started
            trace['solver_status'] = schedule.status
            trace['usage'] = usage_summary(decision, **(accounting | {'twin_calls': 2}),
                                           solver_seconds=trace['solver_seconds'])
            settled = None

            def deliver(_key, payload):
                nonlocal settled
                trace['validated_dispatch'] = asdict(payload)
                trace['delivery_attempts'] += 1
                if condition == 'no_delivery':
                    raise TimeoutError
                commands = dict(payload.commands)
                action = np.asarray([commands[name] for name in names], dtype=space.dtype)
                if env.time_step != cutoff or not space.contains(action):
                    return 'rejected'
                reading, _, done, truncated, _ = env.step([action.tolist()])
                if done or truncated:
                    raise OSError('No settled boundary was returned')
                settled = observation_view(channels, reading[0])
                history[cutoff + 1] = reading[0]
                if condition == 'lost_acknowledgement':
                    raise TimeoutError
                return 'accepted'

            authority = frozenset() if condition == 'revoked' else frozenset({CHARGER})
            delivery = resume_schedule(history_log, plan, request, schedule, episode_id=episode,
                                       evidence_id='stale-evidence' if condition == 'stale_evidence' else evidence_id,
                                       allowed_actions=authority, deliver=deliver)
            trace['delivery'] = delivery
            if settled is None or delivery != 'accepted':
                return trace | {'status': 'fallback', 'reason': delivery}
            trace['observations'].append({'step': cutoff + 1, 'readings': settled})
            key = DispatchId(episode, plan.plan_id, 'schedule')
            settled_frame = sync.sync(controller_view(cutoff + 1, channels, history, [], ViewPolicy(14)))
            energy = settled[EV_SOC] * model.ev_kwh
            trace['aligned_outcomes'] = {
                'settled_step': cutoff + 1, 'observed_ev_energy_kwh': energy,
                'optimizer_ev_prediction_kwh': schedule.rows[0].ev_kwh,
                'observed_minus_optimizer_kwh': energy - schedule.rows[0].ev_kwh,
                'twin_residuals': [asdict(measure_residual(item, settled_frame)) for item in predictions],
            }
            outcome = verify_interval(history_log, key, request, observed_step=env.time_step,
                                      temperature_c=settled[TEMPERATURE], ev_energy_kwh=energy)
            return trace | {'status': outcome, 'reason': outcome, 'settled': settled,
                            'verified_ev_fixture': outcome == 'verified'}
    finally:
        env.close()
