"""Replay distinct EV witnesses and a conditional charging upper bound."""

import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.preference_drift import score_trace
from validate_healthy_reference import replay


def main():
    directory = ROOT / 'configs/simulation'
    healthy = json.loads((directory / 'healthy_reference_v1.json').read_text())
    prefs = json.loads((directory / 'preference_drift_v1.json').read_text())
    winter, = [case for case in healthy['cases'] if case['id'] == 'healthy-winter']
    earlier, = [case for case in prefs['cases'] if case['id'] == 'earlier-ev-deadline']
    contract = prefs['initial_contract']
    config = configuration()
    witnesses = []
    for skip_initial_slots in (0, 3):
        arrival = {}

        def prepare(t, _building, charger, commands):
            if t == 17:
                vehicle = charger.connected_electric_vehicle
                assert vehicle is not None
                arrival.update(step=t, soc=float(vehicle.battery.soc[t]), capacity_kwh=vehicle.battery.capacity,
                               max_kw=charger.max_charging_power, hours=charger.seconds_per_time_step/3600)
            if 17 <= t < 17+skip_initial_slots:
                commands['electric_vehicle_storage_audit_charger'] = 0.

        trace = replay(config, healthy, winter, include_evaluator_state=True, before_action=prepare)
        departure, = score_trace(trace, contract)['departures']
        assert departure['status'] == 'met'
        witnesses.append(dict(skip_initial_slots=skip_initial_slots, departure=departure, arrival=arrival,
                              charges=[r['ev_kwh'] for r in trace['rows'][17:31]]))
    assert witnesses[0]['charges'] != witnesses[1]['charges']
    arrival = witnesses[0]['arrival']
    assert arrival == witnesses[1]['arrival']
    assert abs(arrival['soc']-.3) < 1e-7
    deadline = earlier['changes']['ev_departure_step']
    available = deadline - arrival['step']
    # Even lossless charging at the AC cap cannot deliver more than this.
    upper_soc = arrival['soc'] + available*arrival['hours']*arrival['max_kw']/arrival['capacity_kwh']
    assert upper_soc < contract['ev_target_soc']
    initial_comfort = score_trace(trace, contract)['temperature'][0]
    assert initial_comfort['occupied'] and initial_comfort['violation_c'] > 0
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), witnesses=witnesses,
                  early_deadline=dict(step=deadline, available_intervals=available, lossless_upper_soc=upper_soc,
                                      target=contract['ev_target_soc'], status='infeasible',
                                      assumptions=['Arrival SOC is reset by the fixture', 'Home AC charger only',
                                                   'No energy source other than this charger before the deadline']),
                  full_request=dict(status='infeasible', scope='Hard comfort from the initial interval',
                                    assumption='The occupied band is active on reset, before any action',
                                    evidence=initial_comfort),
                  recovery_eligibility='undetermined',
                  cohort_draft=dict(reactive=[], prevention=[], frozen=False,
                                    exclusions=['No verified full-request recovery witness in this fixture']))
    (ROOT/'reports/setup/ev_feasibility_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print('PASS two distinct EV witnesses and conditional upper bound', upper_soc, flush=True)


if __name__ == '__main__':
    main()
