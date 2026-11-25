"""Verify one reactive and one prevention development case before controller evaluation."""

import hashlib
import json
from datetime import datetime, timezone

from hems_sim.simulation.benchmark_scoring import score_outcome
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.preference_drift import score_trace
from validate_healthy_reference import replay


def main():
    directory = ROOT / 'configs/simulation'
    path = directory / 'cohort_fixture_v1.json'
    cohorts = json.loads(path.read_text(encoding='utf-8'))
    healthy = json.loads((directory / 'healthy_reference_v1.json').read_text(encoding='utf-8'))
    assert healthy['seed'] == cohorts['seed']
    initial = json.loads((directory / 'preference_drift_v1.json').read_text(encoding='utf-8'))['initial_contract']
    config = configuration()
    results = {}
    for mode in ('reactive', 'prevention'):
        case = cohorts[mode]
        base, = [item for item in healthy['cases'] if item['id'] == case['reference']]
        start = base['start']
        handover = case['handover']
        deadline = case.get('departure', initial['ev_departure_step'])
        matched = []
        for witness in (False, True):
            def prepare(t, building, charger, commands):
                if t == handover:
                    inject(building, charger, 'heating' if mode == 'reactive' else 'ev_power', case['fault_factor'], t)
                temperature = float(building.energy_simulation.indoor_dry_bulb_temperature[t])
                if mode == 'reactive' and witness and t >= handover:
                    requested = max(0., .36 + .045*(23.-temperature))
                    commands['cooling_or_heating_device'] = min(1., requested/case['fault_factor'])
                if mode == 'prevention':
                    if t >= 14:
                        commands['cooling_or_heating_device'] = max(-1., min(1., case['heating_bias']+.035*(23.-temperature)))
                    if 17 <= t < deadline and (t < handover or not witness):
                        commands['electric_vehicle_storage_audit_charger'] = 0.

            trace = replay(config, healthy, base, include_evaluator_state=True, before_action=prepare)
            score = score_trace(trace, {**initial, 'ev_departure_step': start+deadline})
            departure, = score['departures']
            outcome = score_outcome(score, mode=mode, handover=start+handover, deadline=start+deadline,
                                    latest_start=start+case['latest_start'] if mode == 'reactive' else None,
                                    verification_steps=case.get('verification_steps'),
                                    authority_ok=True, safety_ok=True, original_contract_retained=True)
            matched.append(dict(witness=witness, **outcome,
                                departure=departure, scores=score, trace=trace))
        control, candidate = matched
        assert control['trace']['rows'][:handover] == candidate['trace']['rows'][:handover]
        handover_state = candidate['scores']['temperature'][handover]
        assert handover_state['occupied']
        assert (handover_state['violation_c'] > 0) == (mode == 'reactive')
        assert not control['success'] and candidate['success'], (mode, control['departure'], candidate['departure'])
        results[mode] = dict(case=case, matched_prefix=True, comparisons=matched)
        print(mode, 'PASS', candidate['restoration_step'], candidate['departure']['soc'], flush=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config,
                  cohort_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), results=results)
    (ROOT/'reports/setup/cohort_witness_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
