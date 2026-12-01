"""Sensor-aware SCM disposition: stage-C replay under a declared sensor model (calibration windows only).

The v3 SCM scales were selected on noise-free evidence; under sensor noise the
filter labels most hours 'unknown'. This script records full-workflow responses
on the CALIBRATION windows under the given sensor model and re-selects the SCM
disposition (scale multiplier, unknown weight, minimum probability) with the
same rule as calibrate_workflow.py stage C. Development/test windows unused.
Writes configs/simulation/scm_policy_<condition>.json and a receipt.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')
from hems_sim.paths import ROOT  # noqa: E402
import calibrate_workflow as cw  # noqa: E402

CONDITIONS = {
    'noise_low': dict(temperature_c=.1, meter_kwh=.05, soc=.01, missing_response_probability=.05),
    'noise_high': dict(temperature_c=.3, meter_kwh=.15, soc=.03, missing_response_probability=.2)}


def collect(job):
    from hems_sim.experiments.home_runtime import run_home
    start, scenario, condition = job
    r = run_home(split='calibration', start=start, seed=2022, scenario=scenario, method='full', transitions=32,
                 tariff='tou', capture_responses=True, observation_noise=CONDITIONS[condition])
    return [dict(opening=x['opening'], settled=x['controller_settled'], local=x['local_step'],
                 predictions=x['response_predictions']) for x in r['rows'] if x['scored']]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--condition', choices=tuple(CONDITIONS), default='noise_high')
    args = parser.parse_args()
    jobs = [(start, scenario, args.condition) for start, scenario in product(cw.WINDOWS, cw.SCENARIOS)]
    with ProcessPoolExecutor(2) as pool:
        traces = dict(zip([(s, c) for s, c, _ in jobs], pool.map(collect, jobs)))
    grid = {}
    for multiplier, unknown, probability in product((1., 2., 5., 10., 20., 50.), (-4., -8., -12., -20.), (.59, .75, .9)):
        policy = dict(scale_multiplier=multiplier, unknown_log_weight=unknown, minimum_probability=probability,
                      minimum_margin=.1)
        grid[json.dumps(policy, sort_keys=True)] = dict(policy=policy, **cw.replay_scores(traces, policy))
    eligible = [k for k, v in grid.items() if v['false_alarms'] == 0] or list(grid)
    chosen = max(eligible, key=lambda k: (round(grid[k]['accuracy'], 9), -grid[k]['false_alarms']))
    reference = grid[json.dumps(dict(scale_multiplier=1., unknown_log_weight=-20., minimum_probability=.59,
                                     minimum_margin=.1), sort_keys=True)]
    out = dict(condition=args.condition, sensor_model=CONDITIONS[args.condition], windows=list(cw.WINDOWS),
               chosen=grid[chosen], v3_reference=reference, grid=list(grid.values()), held_out_used=False)
    (ROOT / f'configs/simulation/scm_policy_{args.condition}.json').write_text(
        json.dumps(dict(grid[chosen]['policy'], sensor_model=CONDITIONS[args.condition],
                        evidence=f'reports/setup/scm_policy_{args.condition}.json'), indent=2) + '\n')
    (ROOT / f'reports/setup/scm_policy_{args.condition}.json').write_text(json.dumps(out, indent=1) + '\n')
    print('chosen', grid[chosen]['policy'], round(grid[chosen]['accuracy'], 3), grid[chosen]['false_alarms'],
          '| v3 reference', round(reference['accuracy'], 3), reference['false_alarms'])


if __name__ == '__main__':
    main()
