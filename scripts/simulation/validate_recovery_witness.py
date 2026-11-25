"""Replay two development witnesses and document cohort eligibility."""

import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.preference_drift import score_trace
from validate_healthy_reference import replay


def main():
    directory = ROOT / 'configs/simulation'
    healthy = json.loads((directory / 'healthy_reference_v1.json').read_text())
    winter, = [case for case in healthy['cases'] if case['id'] == 'healthy-winter']
    contract = json.loads((directory / 'preference_drift_v1.json').read_text())['initial_contract']
    config = configuration()
    handover, latest_start, verification = 14, 22, 3
    witnesses = []
    for delay in (0, 3):
        def prepare(t, building, _charger, commands):
            if t >= handover:
                temperature = float(building.energy_simulation.indoor_dry_bulb_temperature[t])
                commands['cooling_or_heating_device'] = min(1., max(0., .36 + .045*(23.-temperature)))
            if 17 <= t < 17+delay:
                commands['electric_vehicle_storage_audit_charger'] = 0.

        trace = replay(config, healthy, winter, include_evaluator_state=True, before_action=prepare)
        scored = score_trace(trace, contract)
        temperature = scored['temperature']
        assert temperature[handover]['occupied'] and temperature[handover]['violation_c'] > 0
        recovery = next((step for step in range(handover, latest_start+1)
                         if len(temperature[step:step+verification]) == verification
                         and all(row['occupied'] and row['violation_c'] == 0
                                 for row in temperature[step:step+verification])), None)
        departure, = scored['departures']
        assert recovery is not None and departure['status'] == 'met'
        recurrence = next((row['step'] for row in temperature[recovery+verification:]
                           if row['violation_c'] > 0), None)
        witnesses.append(dict(ev_delay_intervals=delay, recovery_start=recovery,
                              verification_end_exclusive=recovery+verification,
                              recurrence=recurrence, departure=departure, scores=scored, trace=trace))
    first, second = witnesses
    assert first['trace']['initial_observation'] == second['trace']['initial_observation']
    assert first['trace']['rows'][:handover] == second['trace']['rows'][:handover]
    assert first['trace']['rows'][handover-1]['observation'] == second['trace']['rows'][handover-1]['observation']
    assert first['trace']['rows'][17]['ev_kwh'] > second['trace']['rows'][17]['ev_kwh']
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config,
                  contract=contract, handover=handover, latest_start=latest_start, verification_steps=verification,
                  witness_policy=dict(heating_bias=.36, heating_gain_per_c=.045, heating_fraction_bounds=[0, 1]),
                  witnesses=witnesses, independent_of_method_results=True,
                  draft_cohorts=dict(reactive_candidates=['nominal-winter-initial-comfort-violation'],
                                     prevention_candidates=[], frozen=False,
                                     undetermined=['Full prevention through the deadline', 'Recovery after injected faults']))
    (ROOT/'reports/setup/recovery_witness_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print('PASS two joint recovery witnesses', [(w['recovery_start'], w['recurrence']) for w in witnesses], flush=True)


if __name__ == '__main__':
    main()
