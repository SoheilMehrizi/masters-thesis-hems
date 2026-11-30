"""Fit the static Gaussian Bayesian diagnosis baseline on fit-split responses only.

Runs the scripted full workflow on every approved fit window and seed for each
catalogue scenario, records the per-hypothesis response predictions issued
before dispatch, labels intervals with the injected cause from the run's
recorded onset, and fits per-channel RMS residual scales. Calibration,
development and test rows are never executed. Writes
configs/simulation/home_bayes_baseline_v1.json and a receipt under reports/setup/.
"""
import argparse
from hashlib import sha256
import json

from hems_sim.paths import ROOT
from hems_sim.experiments.home_runtime import run_home
from hems_sim.diagnosis.bayes_baseline import fit_gaussian_scales
from hems_sim.diagnosis.home_online import response_record
from hems_sim.twins.reference import ReferenceTwin

STATES = ('nominal', 'heating-half', 'cooling-half', 'ev-half', 'battery-discharge-quarter',
          'battery-efficiency-loss', 'heat-and-ev', 'cool-and-battery')
SCENARIOS = dict(zip(STATES, ('healthy', 'heating_capacity', 'cooling_capacity', 'ev_power', 'battery_discharge',
                              'battery_efficiency', 'heating_and_ev', 'cooling_and_battery'), strict=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    config = json.loads((ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_text())
    source = sha256()
    for path in sorted((ROOT / 'src/hems_sim').rglob('*.py')) + [ROOT / 'scripts/simulation/fit_bayes_baseline.py']:
        source.update(str(path.relative_to(ROOT)).encode())
        source.update(path.read_bytes())
    identity = source.hexdigest()
    output = ROOT / 'outputs/bayes_baseline' / identity
    output.mkdir(parents=True, exist_ok=True)
    capacity = ReferenceTwin().nominal_parameters()['stationary_battery']['capacity']
    records, assignments, unsupported = [], [], 0
    for start in config['physical_group_starts']['fit']:
        for seed in config['seeds']:
            for label, scenario in SCENARIOS.items():
                path = output / f'fit-{start}-{seed}-{label}.json'
                assignment = dict(split='fit', start=start, seed=seed, label=label)
                try:
                    run = (json.loads(path.read_text()) if args.resume and path.exists() else
                           run_home(split='fit', start=start, seed=seed, scenario=scenario, transitions=32,
                                    capture_responses=True))
                    if not path.exists():
                        path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                    onset = run['evaluator'].get('onset_step', 16)
                    for row in run['rows']:
                        if not row['scored']:
                            continue
                        record = response_record(row, split='fit', group=f'fit:{start}',
                                                 label=label if row['local_step'] >= onset else 'nominal',
                                                 states=STATES, capacity=capacity)
                        if record is None:
                            unsupported += 1
                        else:
                            records.append(record)
                    assignment['status'] = 'completed'
                except Exception as error:  # retained, never silently dropped
                    assignment.update(status='failed', error=type(error).__name__ + ': ' + str(error))
                assignments.append(assignment)
            print(f'fit {start} {seed}: records={len(records)} unsupported={unsupported}', flush=True)
    failed = [row for row in assignments if row['status'] != 'completed']
    receipt = dict(source_sha256=identity, assignments=assignments, unsupported_intervals=unsupported,
                   held_out_used=False, status='failed_collection' if failed else 'fitted')
    if not failed:
        policy = fit_gaussian_scales(records, STATES)
        policy['version'] = sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
        policy['source_sha256'] = identity
        (ROOT / 'configs/simulation/home_bayes_baseline_v1.json').write_text(
            json.dumps(policy, indent=2) + '\n', encoding='utf-8')
        receipt['policy'] = policy
    (ROOT / 'reports/setup/bayes_baseline_fit.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(receipt['status'], flush=True)


if __name__ == '__main__':
    main()
