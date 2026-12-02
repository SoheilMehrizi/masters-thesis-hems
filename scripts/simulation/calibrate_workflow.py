"""Select development parameters of the full workflow on CALIBRATION windows only.

Stage A  Twin-ranking tolerances (EV kWh, comfort °C·h) - closed-loop sweep.
Stage B  Posterior-support parameters (mass, max hypotheses) - closed-loop sweep,
         using the tolerances chosen in stage A.
Stage C  SCM disposition policy (scale multiplier, unknown log weight, minimum
         probability) - fixed-evidence replay of responses recorded in stage B's
         selected configuration; the replay re-runs the exact diagnosis code.

Selection rule (stated before looking at development data): among configurations
whose calibration means of comfort violation and EV shortfall are not worse than
the reference configuration (zero margin; strictly paired on the same windows,
seed and scenarios), choose the lowest mean energy cost; ties keep the reference.
Stage C maximizes hour-level diagnostic correctness subject to zero false alarms,
where correct means emitting the true cause set, or not emitting a known cause
for a fault outside the catalogue. Development and test windows are never used.
Writes configs/simulation/causal_intervention_v3.json and
reports/setup/workflow_calibration.json.
"""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

SCENARIOS = (
    'healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'unmodeled_ev_power', 'pv_output',
    'battery_discharge', 'battery_efficiency', 'battery_capacity', 'heating_capacity_065', 'cooling_capacity_035',
    'battery_discharge_040', 'battery_efficiency_090', 'heating_and_ev', 'cooling_and_battery', 'pv_overforecast',
    'fixed_load_underforecast', 'occupied_temperature_update', 'earlier_ev_deadline', 'no_delivery', 'stale_plan')
TRUTH = {
    'heating_capacity': ('heating_capacity',), 'cooling_capacity': ('cooling_capacity',), 'ev_power': ('ev_power',),
    'battery_discharge': ('battery_discharge',), 'battery_efficiency': ('battery_efficiency',),
    'heating_and_ev': ('ev_power', 'heating_capacity'), 'cooling_and_battery': ('battery_efficiency', 'cooling_capacity'),
    'unmodeled_ev_power': ('ev_power',), 'heating_capacity_065': ('heating_capacity',),
    'cooling_capacity_035': ('cooling_capacity',), 'battery_discharge_040': ('battery_discharge',),
    'battery_efficiency_090': ('battery_efficiency',), 'pv_output': None, 'battery_capacity': None}
# Structural settings shared by every candidate configuration (not tuned here).
BASE = {'tariff_lookahead': True}
WINDOWS = tuple(json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())['physical_group_starts']['calibration'])


def run(options):
    from hems_sim.experiments.home_runtime import run_home
    keep = options.pop('_keep_responses', False)
    result = run_home(split='calibration', seed=2022, transitions=32, tariff='tou', method='full',
                      capture_responses=keep, **options)
    summary = dict(comfort=result['metrics']['comfort_degree_hours'], cost=result['metrics']['energy_cost'],
                   ev_shortfall=max([r['ev_shortfall_kwh'] for r in result['rows'] if r['ev_shortfall_kwh'] is not None],
                                    default=0.))
    if keep:
        # Replay what the CONTROLLER saw: under a sensor model that is the noisy reading.
        summary['trace'] = [dict(opening=r['opening'], settled=r.get('controller_settled') or r['settled'],
                                 local=r['local_step'],
                                 predictions=r['response_predictions']) for r in result['rows'] if r['scored']]
    return summary


def sweep(pool, configurations, extra):
    jobs = []
    for name, workflow in configurations.items():
        for start, scenario in product(WINDOWS, SCENARIOS):
            jobs.append((name, start, scenario, dict(start=start, scenario=scenario, workflow=workflow, **extra(name))))
    results = list(pool.map(run, [job[3] for job in jobs], chunksize=4))
    table = {}
    for (name, start, scenario, _), result in zip(jobs, results):
        table.setdefault(name, {})[(start, scenario)] = result
    return table


def summarize(rows):
    count = len(rows)
    return {key: sum(r[key] for r in rows.values()) / count for key in ('comfort', 'ev_shortfall', 'cost')}


def select(table, reference):
    means = {name: summarize(rows) for name, rows in table.items()}
    base = means[reference]
    eligible = [name for name, m in means.items()
                if m['comfort'] <= base['comfort'] + 1e-9 and m['ev_shortfall'] <= base['ev_shortfall'] + 1e-9]
    chosen = min(eligible, key=lambda name: (round(means[name]['cost'], 9), name != reference))
    return chosen, means


def replay_scores(traces, policy, capacity=None):
    from hems_sim.diagnosis.home import HomeDiagnosis
    from hems_sim.simulation.home_observations import HomeObservation
    from hems_sim.twins.home import HomePrediction
    from hems_sim.diagnosis.home import HYPOTHESES
    from hems_sim.twins.reference import ReferenceTwin
    if capacity is None:  # reference house; other houses pass their own battery capacity
        capacity = ReferenceTwin().nominal_parameters()['stationary_battery']['capacity']

    def observation(record):
        record = dict(record)
        for key in ('thermal_features', 'meters'):
            record[key] = tuple(tuple(pair) for pair in record[key])
        return HomeObservation(**record)

    correct = false_alarm = total = 0
    for (start, scenario), trace in traces.items():
        model = HomeDiagnosis('replay', trace[0]['opening']['step'], scm_policy=policy)
        for step in trace:
            predictions = [HomePrediction(**step['predictions'][h.name]) for h in HYPOTHESES]
            latest = model.update(observation(step['opening']), observation(step['settled']), predictions,
                                  battery_capacity_kwh=capacity)
            truth = TRUTH.get(scenario, ()) if step['local'] >= 16 else ()
            causes = tuple(sorted(latest.get('causes') or ()))
            emitted = latest['status'] == 'hypothesis'
            total += 1
            if truth is None:
                correct += not (emitted and causes)
            else:
                correct += emitted and causes == tuple(sorted(truth))
            false_alarm += emitted and bool(causes) and truth == ()
    return dict(accuracy=correct / total, false_alarms=false_alarm, hours=total)


def main():
    receipt = dict(selection_rule=__doc__.split('Selection rule')[1].split('Writes')[0].strip(),
                   windows=['calibration:%d' % w for w in WINDOWS], seed=2022, tariff='tou', held_out_used=False)
    with ProcessPoolExecutor(2) as pool:
        # Stage A: Twin-ranking tolerances (support, EV kWh, comfort °C·h), MAP candidate generation.
        stage_a = {f'tol_ev{ev}_c{c}': dict(BASE, ranking_tolerances=[0., ev, c])
                   for ev, c in product((0., .05), (0., .01, .05, .1))}
        table = sweep(pool, stage_a, lambda name: {})
        chosen_a, means_a = select(table, 'tol_ev0.0_c0.0')
        receipt['stage_a'] = dict(means=means_a, chosen=chosen_a, reference='tol_ev0.0_c0.0')
        tolerances = stage_a[chosen_a]['ranking_tolerances']
        print('stage A', chosen_a, means_a[chosen_a], flush=True)

        # Stage B: posterior-support parameters with the chosen tolerances.
        stage_b = {'map': dict(BASE, ranking_tolerances=tolerances)}
        stage_b.update({f'support_m{m}_k{k}': dict(BASE, ranking_tolerances=tolerances, support_mass=m, support_max=k)
                        for m, k in product((.9, .95, .99), (2, 3, 5))})
        table = sweep(pool, stage_b, lambda name: {'candidate_generation': 'map' if name == 'map' else 'posterior_support'})
        chosen_b, means_b = select(table, 'map')
        receipt['stage_b'] = dict(means=means_b, chosen=chosen_b, reference='map')
        print('stage B', chosen_b, means_b[chosen_b], flush=True)

        # Stage C: record responses under the selected configuration, then replay the diagnosis.
        workflow = stage_b[chosen_b]
        generation = 'map' if chosen_b == 'map' else 'posterior_support'
        jobs = [dict(start=start, scenario=scenario, workflow=workflow, candidate_generation=generation,
                     _keep_responses=True) for start, scenario in product(WINDOWS, SCENARIOS)]
        traces = {(job['start'], job['scenario']): r['trace']
                  for job, r in zip(jobs, pool.map(run, [dict(j) for j in jobs]))}
    grid = {}
    for multiplier, unknown, probability in product((.5, 1., 2., 5., 10., 20.), (-4., -8., -12., -20.), (.59, .75, .9)):
        policy = dict(scale_multiplier=multiplier, unknown_log_weight=unknown, minimum_probability=probability,
                      minimum_margin=.1)
        grid[json.dumps(policy, sort_keys=True)] = dict(policy=policy, **replay_scores(traces, policy))
    default = json.dumps(dict(scale_multiplier=1., unknown_log_weight=-12., minimum_probability=.59,
                              minimum_margin=.1), sort_keys=True)
    eligible = [key for key, row in grid.items() if row['false_alarms'] == 0]
    chosen_c = max(eligible, key=lambda key: (round(grid[key]['accuracy'], 9), key == default))
    receipt['stage_c'] = dict(grid=list(grid.values()), chosen=grid[chosen_c], reference=grid[default])
    print('stage C', grid[chosen_c], 'reference', grid[default], flush=True)

    config = dict(json.loads((ROOT / 'configs/simulation/causal_intervention_v2.json').read_text()))
    config.update(version='causal-intervention-v3', tariff_lookahead=True, status='calibration_selected_development_pending',
                  ranking_tolerances=tolerances, candidate_generation=generation,
                  support_mass=workflow.get('support_mass', config['support_mass']),
                  support_max=workflow.get('support_max', config['support_max']),
                  scm_policy=grid[chosen_c]['policy'],
                  evidence='reports/setup/workflow_calibration.json',
                  notes='Selected on calibration windows only by the rule in scripts/simulation/calibrate_workflow.py.')
    receipt['config'] = config
    receipt['source_sha256'] = sha256(b''.join(p.read_bytes() for p in sorted((ROOT / 'src/hems_sim').rglob('*.py')))).hexdigest()
    (ROOT / 'configs/simulation/causal_intervention_v3.json').write_text(json.dumps(config, indent=2) + '\n')
    (ROOT / 'reports/setup/workflow_calibration.json').write_text(json.dumps(receipt, indent=1, default=str) + '\n')
    print('wrote causal_intervention_v3.json', flush=True)


if __name__ == '__main__':
    main()
