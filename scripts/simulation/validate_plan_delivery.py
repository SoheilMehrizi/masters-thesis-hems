"""Replay a valid plan and four isolated delivery/validation failures."""

import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.plan_delivery import ChargePlan, Delivery, validate_charge
from validate_healthy_reference import replay


def main():
    config = configuration()
    fixture = json.loads((ROOT / 'configs/simulation/healthy_reference_v1.json').read_text())
    case, = [case for case in fixture['cases'] if case['id'] == 'healthy-winter']
    start = case['start']
    issue_step = start + 17  # First connected interval after the scheduled arrival.
    results = {}
    for label, offset, versions in [('valid', 0, (2, 2)), ('delayed', 1, (2, 2)),
                                    ('missing', None, (2, 2)), ('stale_preference', 0, (1, 2)),
                                    ('stale_plan', 0, (2, 1))]:
        preference_version, plan_version = versions
        plan = ChargePlan(preference_version, plan_version, issue_step, 1.)
        delivery = Delivery(plan, None if offset is None else issue_step + offset)
        decisions = []

        def prepare(t, _building, charger, commands):
            step = start + t
            if step not in (issue_step, issue_step + 1):
                return
            received = delivery.receive(step)
            fraction, status = validate_charge(received, step=step, preference_version=2, plan_version=2,
                                               connected=charger.connected_electric_vehicle is not None)
            commands['electric_vehicle_storage_audit_charger'] = fraction
            decisions.append(dict(step=step, received=received is not None, status=status, applied=fraction))

        trace = replay(config, fixture, case, include_evaluator_state=True, before_action=prepare)
        rows = trace['rows']
        statuses = [row['status'] for row in decisions]
        expected = {'valid': ['accepted', 'missing'], 'delayed': ['missing', 'wrong_interval'],
                    'missing': ['missing', 'missing'], 'stale_preference': ['stale_version', 'missing'],
                    'stale_plan': ['stale_version', 'missing']}
        assert statuses == expected[label]
        if label == 'valid':
            assert rows[17]['ev_kwh'] > 0
        else:
            assert rows[:17] == results['valid']['trace']['rows'][:17]
            assert rows[17]['ev_kwh'] == 0
        assert rows[18]['ev_kwh'] == 0
        results[label] = dict(decisions=decisions, trace=trace)
        print(label, 'PASS', statuses, flush=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config,
                  reference=fixture, results=results)
    (ROOT / 'reports/setup/plan_delivery_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
