"""Audit actual draft roster assignments and check evidence access boundaries."""

import json
from copy import deepcopy
from hashlib import sha256

from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT


def main():
    path = ROOT/'configs/simulation/benchmark_split_candidate_v1.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    roster = split_roster(manifest)
    assert len(roster) == 16
    rejected = []

    def reject(label, check):
        try:
            check()
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError(f'Leakage check accepted: {label}')

    for episode_id, assignment in roster.items():
        split = assignment['split']
        low, high = assignment['access_start'], assignment['access_end']
        assert split_access(roster, split, episode_id, low) == assignment
        assert split_access(roster, split, episode_id, high-1) == assignment
        reject('earlier_than_history', lambda: split_access(roster, split, episode_id, low-1))
        reject('later_than_forecast', lambda: split_access(roster, split, episode_id, high))
        other = 'fit' if split != 'fit' else 'test'
        reject('wrong_split', lambda: split_access(roster, other, episode_id, low))
    for label, changes in [
        ('pilot_exposed_test', {'start': 6576}),
        ('reserved_in_development', {'split': 'development'}),
        ('cross_split_template', {'template_family': 'constraint-first'}),
        ('lost_generalization_flag', {'generalization': False}),
    ]:
        candidate = deepcopy(manifest)
        candidate['groups'][-1].update(changes)
        reject(label, lambda: split_roster(candidate))
    candidate = deepcopy(manifest)
    candidate['groups'][1]['start'] = manifest['groups'][-1]['start'] - 90
    reject('overlapping_access_envelopes', lambda: split_roster(candidate))
    candidate = deepcopy(manifest)
    candidate['forecast_lead_rows'] = -1
    reject('negative_forecast_row_budget', lambda: split_roster(candidate))
    assignment = next(iter(roster.values()))
    reject('fractional_evidence_row', lambda: split_access(
        roster, assignment['split'], assignment['id'], assignment['access_start'] + 0.5))
    report = dict(status='PASS', split_status=manifest['status'],
                  manifest_sha256=sha256(path.read_bytes()).hexdigest(),
                  assignments=roster, reservation_details=manifest['reservation_details'],
                  rejected_checks={label: rejected.count(label) for label in sorted(set(rejected))},
                  test_simulation_executed=False)
    (ROOT/'reports/setup/benchmark_split_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(f'PASS {len(roster)} assignments and {len(rejected)} rejection checks')


if __name__ == '__main__':
    main()
