"""Validate isolated confirmed preference updates against matched nominal runs."""
import hashlib
import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.preference_drift import contract_at, score_trace
from validate_healthy_reference import replay


def main():
    directory = ROOT / 'configs/simulation'
    path = directory / 'preference_drift_v1.json'
    healthy_path = directory / 'healthy_reference_v1.json'
    fixture = json.loads(path.read_text(encoding='utf-8'))
    healthy = json.loads(healthy_path.read_text(encoding='utf-8'))
    reference, = [case for case in healthy['cases'] if case['id'] == fixture['reference_case']]
    config = configuration()
    initial = fixture['initial_contract']
    trace = replay(config, healthy, reference, include_evaluator_state=True)
    baseline = score_trace(trace, initial)
    old_departure, = baseline['departures']
    assert old_departure['status'] == 'met'
    assert not trace['rows'][old_departure['step'] - reference['start']]['connected']
    results = []
    for case in fixture['cases']:
        matched = replay(config, healthy, reference, include_evaluator_state=True)
        assert trace == matched, 'Plant or action trace changed in isolated comparison'
        confirmation = case['confirmation']
        onset = confirmation['step']
        assert contract_at(initial, case, onset-1) == initial
        active = contract_at(initial, case, onset)
        assert active == {**initial, **case['changes'], 'version': confirmation['version']}
        scored = score_trace(matched, initial, case)
        for before, after in zip(baseline['temperature'], scored['temperature'], strict=True):
            assert before['temperature_c'] == after['temperature_c']
            if before['step'] < onset:
                assert before == after
        departure, = scored['departures']
        index = onset - reference['start']
        if case['id'] == 'occupied-temperature-update':
            at_confirmation = scored['temperature'][index]
            assert at_confirmation['occupied'] and at_confirmation['violation_c'] > 0
            assert at_confirmation['violation_c'] != baseline['temperature'][index]['violation_c']
            assert {k: v for k, v in departure.items() if k != 'version'} == {
                k: v for k, v in old_departure.items() if k != 'version'}
        elif case['id'] == 'earlier-ev-deadline':
            assert departure['step'] < old_departure['step'] and departure['status'] == 'missed'
            assert all(a['violation_c'] == b['violation_c'] for a, b in zip(
                baseline['temperature'], scored['temperature'], strict=True))
        else:
            raise ValueError(f"Missing validation checks for {case['id']}")
        results.append(dict(case=case, status='PASS', plant_trace_exact=True,
                            at_confirmation=scored['temperature'][index],
                            matched_at_confirmation=baseline['temperature'][index], scores=scored))
        print(case['id'], 'PASS', departure, flush=True)
    invalid = {**fixture['cases'][0], 'confirmation': {'step': 24, 'version': 3, 'supersedes': 2}}
    try:
        contract_at(initial, invalid, 24)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted confirmation against a stale contract')
    evidence = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), configuration=config,
                    fixture=fixture, healthy_fixture=healthy, stale_confirmation_rejected=True,
                    input_hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (path, healthy_path)},
                    baseline=baseline, matched_plant_trace=trace, results=results)
    (ROOT / 'reports/setup/preference_drift_validation.json').write_text(
        json.dumps(evidence, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
