"""Fit/calibrate online responses, then check the frozen policy in closed loop.

Every assigned run and unsupported interval is retained. Test rows are never
opened. A passing calibration does not imply passing development or promotion.
"""
import argparse
from hashlib import sha256
import json

from hems_sim.paths import ROOT
from hems_sim.experiments.home_runtime import run_home
from hems_sim.diagnosis.home_calibration import fit_scales, score
from hems_sim.diagnosis.home_online import response_record, select_policy
from hems_sim.twins.reference import ReferenceTwin

STATES = ('nominal', 'heating-half', 'cooling-half', 'ev-half', 'battery-discharge-quarter',
          'battery-efficiency-loss', 'heat-and-ev', 'cool-and-battery')
SCENARIOS = dict(zip((*STATES, 'unknown'), ('healthy', 'heating_capacity', 'cooling_capacity', 'ev_power',
    'battery_discharge', 'battery_efficiency', 'heating_and_ev', 'cooling_and_battery', 'unmodeled_ev_power'), strict=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    config_bytes = (ROOT / 'configs/simulation/notebook_study_candidate_v1.json').read_bytes()
    config = json.loads(config_bytes)
    source = sha256()
    for path in sorted((ROOT / 'src/hems_sim').rglob('*.py')) + [ROOT / 'scripts/simulation/validate_home_online.py']:
        source.update(str(path.relative_to(ROOT)).encode())
        source.update(path.read_bytes())
    identity = source.hexdigest()
    output = ROOT / 'outputs/home_online' / identity
    output.mkdir(parents=True, exist_ok=True)
    report_path = ROOT / 'reports/setup/home_online_validation.json'
    report = dict(status='collecting', source_sha256=identity, config_sha256=sha256(config_bytes).hexdigest(),
                  held_out_used=False, controller_default_activated=False, assignments=[],
                  scope='exact public meters, abrupt catalogue faults, scripted controller, approved windows',
                  unsupported_contexts=['noise/delay', 'PV/forecast separation', 'battery capacity',
                                        'cascades', 'general model mismatch', 'unexcited mechanisms'])
    capacity = ReferenceTwin().nominal_parameters()['stationary_battery']['capacity']
    policy = None
    def save():
        report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    for split in ('fit', 'calibration', 'development'):
        records = []
        assigned_intervals = unsupported = 0
        failed = []
        for start in config['physical_group_starts'][split]:
            for seed in config['seeds']:
                for label, scenario in SCENARIOS.items():
                    settings = dict(split=split, start=start, seed=seed, scenario=scenario, transitions=32,
                                    capture_responses=True, response_policy=policy if split == 'development' else None)
                    path = output / f'{split}-{start}-{seed}-{label}.json'
                    assignment = dict(split=split, start=start, seed=seed, label=label)
                    try:
                        run = json.loads(path.read_text()) if args.resume and path.exists() else run_home(**settings)
                        if not path.exists():
                            path.write_text(json.dumps(run, allow_nan=False) + '\n', encoding='utf-8')
                        assignment.update(status='completed', path=str(path.relative_to(ROOT)),
                                          sha256=sha256(path.read_bytes()).hexdigest())
                        for row in run['rows']:
                            if not row['scored']:
                                continue
                            assigned_intervals += 1
                            record = response_record(row, split=split, group=f'{split}:{start}',
                                label=label if row['local_step'] >= run['evaluator'].get('onset_step', 16) else 'nominal', states=STATES, capacity=capacity)
                            if record is None:
                                unsupported += 1
                            else:
                                records.append(record)
                    except Exception as error:
                        assignment.update(status='failed', error=type(error).__name__ + ': ' + str(error))
                        failed.append(assignment)
                    report['assignments'].append(assignment)
                print(f'{split} {start} {seed}: supported={len(records)} unsupported={unsupported} failures={len(failed)}', flush=True)
                save()
        report[split + '_collection'] = dict(assigned_intervals=assigned_intervals, unsupported_intervals=unsupported,
                                            failed_assignments=failed)
        if failed:
            report['status'] = 'failed_' + split + '_collection'
            save()
            return
        if split == 'fit':
            report['parameters'] = fit_scales(records, STATES)
        elif split == 'calibration':
            report['calibration'] = select_policy(records, STATES, report['parameters'])
            if report['calibration']['status'] != 'candidate_pass':
                report['status'] = 'insufficient_online_support'
                save()
                return
            policy = dict(schema='home-online-response-v1', status='calibration_pass', states=STATES,
                          parameters=report['parameters'], threshold=report['calibration']['selected_threshold'],
                          margin=.1, supported_labels=report['calibration']['supported_labels'], held_out_used=False,
                          source_sha256=identity, config_sha256=report['config_sha256'])
            # Frozen before any development execution. Not a deployment artifact.
            (output / 'candidate.json').write_text(json.dumps(policy, indent=2) + '\n', encoding='utf-8')
            report['candidate_path'] = str((output / 'candidate.json').relative_to(ROOT))
        else:
            report['development'] = score(records, STATES, report['parameters'], policy['threshold'])
            report['status'] = 'development_pass' if report['development']['errors'] == 0 else 'development_failed'
            report['development']['coverage_all_assigned_intervals'] = report['development']['accepted'] / assigned_intervals
        save()
    print(report['status'], flush=True)


if __name__ == '__main__':
    main()
