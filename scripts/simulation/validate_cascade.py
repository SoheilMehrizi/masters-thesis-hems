"""Development cascade pilot with a separate, settled-load service guard."""

import json
from datetime import datetime, timezone

from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration
from validate_healthy_reference import replay


def main():
    config = configuration()
    fixture = json.loads((ROOT / 'configs/simulation/healthy_reference_v1.json').read_text())
    winter, = [case for case in fixture['cases'] if case['id'] == 'healthy-winter']
    limit = 6.
    onset = 14
    deadline = 22
    trials = []
    for target in (19., 20., 21., 22., 23.):
        branches = {}
        for limit_enabled, derated in ((True, False), (True, True), (False, False), (False, True)):
            def prepare(t, building, charger, commands):
                commands['electrical_storage'] = 0.
                temperature = float(building.energy_simulation.indoor_dry_bulb_temperature[t])
                commands['cooling_or_heating_device'] = .6 if temperature < target else 0.
                if t == onset and derated:
                    inject(building, charger, 'heating', .6, t)
                if t == 0 and limit_enabled:
                    charge = charger.update_connected_electric_vehicle_soc

                    def bounded_charge(fraction):
                        step = building.time_step
                        # In this single-charger fixture the pinned dispatcher
                        # executes these loads before the charger action.
                        base = sum(float(device.electricity_consumption[step]) for device in (
                            building.heating_device, building.cooling_device, building.dhw_device,
                            building.non_shiftable_load_device, building.electrical_storage))
                        base += float(building.solar_generation[step])
                        if base > limit + 1e-5:
                            raise ValueError(f'Uncontrollable import exceeds fixture limit at {step}')
                        headroom = max(0., limit-base)
                        charge(min(fraction, headroom/charger.max_charging_power))

                    charger.update_connected_electric_vehicle_soc = bounded_charge

            def collect(t, building, _charger, row):
                row['heat_kwh'] = float(building.heating_device.electricity_consumption[t])
                if limit_enabled:
                    assert row['net_kwh'] <= limit + 1e-5

            trial_fixture = {**fixture, 'transitions': 24, 'require_storage_cycle': False}
            trace = replay(config, trial_fixture, winter, include_evaluator_state=True,
                           before_action=prepare, after_action=collect)['rows']
            branches[limit_enabled, derated] = trace
        healthy, degraded, free_healthy, free_degraded = [branches[key] for key in (
            (True, False), (True, True), (False, False), (False, True))]
        assert healthy[:onset] == degraded[:onset] and free_healthy[:onset] == free_degraded[:onset]
        metrics = []
        for limited, faulted in branches:
            rows = branches[limited, faulted]
            metrics.append(dict(limited=limited, derated=faulted,
                                heating_on_intervals=sum(r['heat_kwh'] > 1e-5 for r in rows[17:deadline]),
                                soc_at_deadline=rows[deadline-1]['ev_soc_after'],
                                peak_import_kw=max(r['net_kwh'] for r in rows),
                                trace=rows))
        h, d, fh, fd = metrics
        supported = (d['heating_on_intervals'] > h['heating_on_intervals']
                     and d['soc_at_deadline'] < h['soc_at_deadline']
                     and fh['soc_at_deadline'] == fd['soc_at_deadline'])
        trials.append(dict(temperature_target_c=target, supports_mediation=supported, branches=metrics))
        print(target, [(r['heating_on_intervals'], round(r['soc_at_deadline'], 4)) for r in metrics], supported, flush=True)
    assert any(trial['supports_mediation'] for trial in trials), 'No matched case reproduced mediation'
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config,
                  limit_kw=limit, onset=onset, ev_deadline=deadline, trials=trials)
    (ROOT / 'reports/setup/cascade_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
