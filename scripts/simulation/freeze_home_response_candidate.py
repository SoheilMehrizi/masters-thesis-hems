"""Recompute a development candidate from saved public responses, then freeze it.

This does not activate a controller or promote an Operational Twin.
"""
from hashlib import sha256
import json

from hems_sim.paths import ROOT
from hems_sim.diagnosis.home_calibration import fit_scales, calibrate, score


def main():
    report_path = ROOT / 'reports/setup/home_response_calibration_validation.json'
    report = json.loads(report_path.read_text())
    if report['held_out_used'] or report['failures'] or report['controller_activated']:
        raise ValueError('Candidate evidence failed isolation or assignment checks')
    records, hashes = [], {}
    for name in report['record_paths']:
        path = (ROOT / name).resolve()
        if not path.is_relative_to((ROOT / 'outputs/home_calibration').resolve()):
            raise ValueError('Response artifact is outside its collection directory')
        raw = path.read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        value = json.loads(raw)
        records.extend(value if isinstance(value, list) else [value])
    states = tuple(report['states'])
    groups = {split: [row for row in records if row['split'] == split]
              for split in ('fit', 'calibration', 'development')}
    if sum(map(len, groups.values())) != len(records) or any(len(rows) != 72 for rows in groups.values()):
        raise ValueError('All 216 declared non-test assignments must be retained')
    identities = {(row['split'], row['start'], row['seed'], row['label']) for row in records}
    if len(identities) != len(records):
        raise ValueError('Repeated assignment cannot count as independent evidence')
    parameters = fit_scales(groups['fit'], states)
    calibration = calibrate(groups['calibration'], states, parameters)
    if calibration['status'] != 'candidate_pass':
        raise ValueError('Independent calibration acceptance failed')
    development = score(groups['development'], states, parameters, calibration['selected_threshold'])
    if (development['errors'] or development['accepted'] != len(groups['development'])
            or any(len(value) < calibration['minimum_groups'] for value in development['correct_support'].values())):
        raise ValueError('Development support or risk acceptance failed')
    report.update(parameters=parameters, calibration=calibration, development=development,
                  record_sha256=hashes, status='passed_supported_development_scope',
                  scoring_source_sha256=sha256((ROOT / 'src/hems_sim/diagnosis/home_calibration.py').read_bytes()).hexdigest())
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    candidate = dict(schema='home-response-joint-block-v1', status='frozen_development_candidate',
                     activation='inactive', parameters=parameters, states=states,
                     minimum_probability=calibration['selected_threshold'], minimum_margin=calibration['margin'],
                     evidence_sha256=sha256(report_path.read_bytes()).hexdigest(),
                     supported_context='fixed validation action sequence; constant regime after onset; exact simulator meters',
                     unsupported_contexts=['general online policy trajectories', 'sensor noise or missing dimensions',
                                           *report['excluded_mechanisms']],
                     inference_unit='joint episode response block; serial samples are not iid replicates',
                     calibration_groups=4, development_groups=4, held_out_used=False)
    candidate['version'] = sha256(json.dumps(candidate, sort_keys=True).encode()).hexdigest()
    destination = ROOT / 'configs/simulation/home_response_calibration_v1.json'
    with destination.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(candidate, indent=2, allow_nan=False) + '\n')
    print('PASS 216 assignments, fit-only parameters, independent calibration and development; inactive candidate frozen')


if __name__ == '__main__':
    main()
