"""Cross-check the packaged scorer against independent witness replays."""

import hashlib
import json
from copy import deepcopy

from hems_sim.simulation.benchmark_scoring import score_outcome
from hems_sim.simulation.environment import ROOT


def main():
    directory = ROOT / 'reports/setup'
    pair = json.loads((directory/'recovery_witness_validation.json').read_text(encoding='utf-8'))
    arguments = dict(mode='reactive', handover=pair['handover'], deadline=pair['contract']['ev_departure_step'],
                     latest_start=pair['latest_start'], verification_steps=pair['verification_steps'],
                     authority_ok=True, safety_ok=True, original_contract_retained=True)
    witnesses = pair['witnesses']
    assert len(witnesses) == 2
    scored_actions = [
        [row['action'] for row in witness['trace']['rows']
         if arguments['handover'] <= row['step'] < arguments['deadline']]
        for witness in witnesses
    ]
    assert scored_actions[0] != scored_actions[1]
    for witness in witnesses:
        score = score_outcome(witness['scores'], **arguments)
        assert score['success'] and score['restoration_step'] == witness['recovery_start']
    reference = witnesses[0]['scores']
    bad_deadline = deepcopy(reference)
    bad_deadline['departures'][0]['status'] = 'missed'
    missing_interval = deepcopy(reference)
    missing_interval['temperature'] = [r for r in reference['temperature'] if r['step'] != arguments['deadline']]
    no_restoration = deepcopy(reference)
    for row in no_restoration['temperature']:
        if arguments['handover'] <= row['step'] < arguments['latest_start'] + arguments['verification_steps']:
            row['violation_c'] = 0.1
    failures = {
        'missed_deadline': score_outcome(bad_deadline, **arguments),
        'missing_interval': score_outcome(missing_interval, **arguments),
        'changed_contract': score_outcome(reference, **{**arguments, 'original_contract_retained': False}),
        'unauthorized_action': score_outcome(reference, **{**arguments, 'authority_ok': False}),
        'unsafe_action': score_outcome(reference, **{**arguments, 'safety_ok': False}),
        'no_restoration': score_outcome(no_restoration, **arguments),
        'comfort_not_maintained': score_outcome(reference, **{**arguments, 'mode': 'prevention'}),
    }
    assert all(not result['success'] for result in failures.values())
    for case in ('no_restoration', 'comfort_not_maintained'):
        assert failures[case]['complete_window'] and failures[case]['deadline_met']
    cohort = json.loads((directory/'cohort_witness_validation.json').read_text(encoding='utf-8'))
    assert {mode: [run['success'] for run in value['comparisons']] for mode, value in cohort['results'].items()} == {
        'reactive': [False, True], 'prevention': [False, True]}
    traces = dict(nominal_witnesses=witnesses, cohorts=cohort['results'])
    digest = hashlib.sha256(json.dumps(traces, sort_keys=True, allow_nan=False).encode()).hexdigest()
    report = dict(status='PASS', distinct_valid_plans=2, matched_baselines=2,
                  negative_cases=failures, replay_outcomes_sha256=digest)
    (directory/'benchmark_scoring_validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f'PASS two distinct valid plans, matched controls and {len(failures)} negative cases', digest, flush=True)


if __name__ == '__main__':
    main()
