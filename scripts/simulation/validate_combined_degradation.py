"""Replay the three approved simultaneous pairs with isolated controls."""

import json
from datetime import datetime, timezone

from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.forecast_error import ForecastBias, OnlineForecast
from hems_sim.simulation.plan_delivery import ChargePlan, Delivery, validate_charge
from hems_sim.simulation.preference_drift import score_trace
from validate_healthy_reference import replay


def main():
    config = configuration()
    directory = ROOT / 'configs/simulation'
    healthy = json.loads((directory / 'healthy_reference_v1.json').read_text())
    preferences = json.loads((directory / 'preference_drift_v1.json').read_text())
    winter, = [case for case in healthy['cases'] if case['id'] == 'healthy-winter']
    start = winter['start']
    earlier, = [case for case in preferences['cases'] if case['id'] == 'earlier-ev-deadline']
    groups = {}
    for group in ('heating_and_pv_forecast', 'capacity_and_efficiency_model', 'earlier_deadline_and_delay'):
        variants = {}
        for left, right in [(False, False), (True, False), (False, True), (True, True)]:
            issues, decisions, capacities = [], [], []
            def run(model=False):
                forecast = OnlineForecast(start, 6, ForecastBias('pv_kwh', start+34, start+42, 1.3, 0.)
                                          if group == 'heating_and_pv_forecast' and right else None)

                def receive(step, *values):
                    issues.append(forecast.issue(step, *values))

                def prepare(t, building, charger, commands):
                    if group == 'heating_and_pv_forecast' and left and t == 16:
                        inject(building, charger, 'heating', .5, t)
                    if group == 'capacity_and_efficiency_model' and t == 2:
                        if left and not model:
                            inject(building, charger, 'battery_capacity', .5, t)
                        if right and model:
                            inject(building, charger, 'battery_efficiency', .8, t)
                    if group == 'earlier_deadline_and_delay' and t in (17, 18):
                        version = 2 if left else 1
                        plan = ChargePlan(version, 1, start+17, 1.)
                        delivery = Delivery(plan, start+(18 if right else 17))
                        fraction, status = validate_charge(delivery.receive(start+t), step=start+t,
                                                           preference_version=version, plan_version=1,
                                                           connected=charger.connected_electric_vehicle is not None)
                        commands['electric_vehicle_storage_audit_charger'] = fraction
                        decisions.append(status)

                def collect(t, building, _charger, _row):
                    if group == 'capacity_and_efficiency_model' and not model:
                        capacities.append(float(building.electrical_storage.degraded_capacity))

                return replay(config, healthy, winter, include_evaluator_state=True, before_action=prepare,
                              after_action=collect, on_interval_start=receive
                              if group == 'heating_and_pv_forecast' else None)

            trace = run()
            entry = dict(trace=trace, issues=issues, decisions=decisions, capacities=capacities)
            if group == 'capacity_and_efficiency_model':
                entry['candidate'] = run(model=True)
            if group == 'earlier_deadline_and_delay':
                entry['departure'], = score_trace(trace, preferences['initial_contract'], earlier if left else None)['departures']
            variants[left, right] = entry
        control, first, second, joint = [variants[key] for key in [(False, False), (True, False), (False, True), (True, True)]]
        if group == 'heating_and_pv_forecast':
            assert control['trace'] == second['trace'] and first['trace'] == joint['trace'] != control['trace']
            assert control['issues'] == first['issues'] and second['issues'] == joint['issues'] != control['issues']
        elif group == 'capacity_and_efficiency_model':
            assert control['trace'] == second['trace'] and first['trace'] == joint['trace'] != control['trace']
            assert control['candidate'] == first['candidate'] and second['candidate'] == joint['candidate'] != control['candidate']
            assert joint['capacities'] == first['capacities'] and joint['capacities'][2] < control['capacities'][2]
        else:
            assert control['trace'] == first['trace'] and second['trace'] == joint['trace'] != control['trace']
            assert joint['decisions'] == ['missing', 'wrong_interval']
            assert joint['departure']['status'] == 'missed'
            assert joint['departure']['soc'] < first['departure']['soc']
            assert second['departure']['status'] == 'met'
        labels = ('control', 'left_only', 'right_only', 'joint')
        groups[group] = dict(zip(labels, (control, first, second, joint), strict=True))
        print(group, 'PASS', flush=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config,
                  fixture=healthy, results=groups)
    (ROOT / 'reports/setup/combined_degradation_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
