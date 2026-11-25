"""Validate isolated equipment changes and separate predictive mismatch rollouts."""

import json
import subprocess
from datetime import datetime, timezone

from hems_sim.simulation.degradation import inject, install_thermal_mismatch
from hems_sim.simulation.environment import ROOT, configuration
from validate_healthy_reference import replay


CASES = [
    ('heating', 'winter', 16, .5, 'plant'),
    ('cooling', 'summer', 16, .5, 'plant'),
    ('ev_power', 'winter', 17, .5, 'plant'),
    ('pv_output', 'summer', 16, .5, 'plant'),
    ('battery_discharge', 'winter', 24, .25, 'plant'),
    ('battery_capacity', 'winter', 2, .5, 'plant'),
    ('battery_efficiency', 'winter', 2, .8, 'plant'),
    ('thermal_mismatch', 'winter', 16, .03, 'operational_candidate'),
    ('battery_efficiency', 'winter', 2, .8, 'operational_candidate'),
]


def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    head = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    assert head == config['expected_commit']
    assert not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    fixture = json.loads((ROOT / 'configs/simulation/healthy_reference_v1.json').read_text())
    cases = {case['id'].removeprefix('healthy-'): case for case in fixture['cases']}

    def run(season, mechanism=None, onset=None, factor=None):
        before = {}
        hook = None

        def prepare(t, building, charger, _commands):
            nonlocal hook
            battery = building.electrical_storage
            stored = float(battery.energy_init)
            if t == onset:
                if mechanism == 'thermal_mismatch':
                    hook = install_thermal_mismatch(building, onset, factor)
                else:
                    inject(building, charger, mechanism, factor, t)
            assert abs(battery.energy_init - stored) < 1e-9
            before[t] = stored

        def collect(t, building, _charger, row):
            battery = building.electrical_storage
            stored = float(battery.soc[t])*battery.capacity
            flow = row['battery_kwh']
            eta = float(battery.round_trip_efficiency)
            transfer = flow*eta if flow >= 0 else flow/eta
            assert abs(stored - before[t] - transfer) < 1e-5
            row.update(heating_kwh=float(building.heating_demand[t]), cooling_kwh=float(building.cooling_demand[t]),
                       temperature_c=float(building.energy_simulation.indoor_dry_bulb_temperature[t]),
                       stored_kwh=stored, stored_before_kwh=before[t],
                       usable_capacity_kwh=float(battery.degraded_capacity), efficiency=eta,
                       usable_soc=stored/float(battery.degraded_capacity))

        try:
            return replay(config, fixture, cases[season], before_action=prepare, after_action=collect)['rows']
        finally:
            if hook is not None:
                hook.remove()

    controls = {season: run(season) for season in cases}
    results = []
    for mechanism, season, onset, factor, layer in CASES:
        healthy = controls[season]
        changed = run(season, mechanism, onset, factor)
        assert changed[:onset] == healthy[:onset]
        assert [r['action'] for r in changed] == [r['action'] for r in healthy]
        assert healthy[onset]['stored_before_kwh'] == changed[onset]['stored_before_kwh']
        if mechanism == 'pv_output':
            assert all(abs(b['pv_kwh'] - a['pv_kwh']*factor) < 2e-6
                       for a, b in zip(healthy[onset:], changed[onset:], strict=True))
        elif mechanism == 'ev_power':
            assert max(r['ev_kwh'] for r in changed[onset:]) <= 7.2*factor + 1e-5
            assert changed[onset]['ev_kwh'] < healthy[onset]['ev_kwh']
        elif mechanism in ('heating', 'cooling'):
            key = f'{mechanism}_kwh'
            assert sum(r[key] for r in changed[onset:]) < sum(r[key] for r in healthy[onset:])
        elif mechanism == 'battery_discharge':
            assert abs(changed[onset]['battery_kwh']) < abs(healthy[onset]['battery_kwh'])
            assert all(r['battery_kwh'] >= -1.61*factor-1e-5 for r in changed[onset:])
        elif mechanism == 'battery_capacity':
            assert changed[onset]['usable_capacity_kwh'] < healthy[onset]['usable_capacity_kwh']
            assert all(r['usable_soc'] < 1.0002 for r in changed[onset:])
        elif mechanism == 'battery_efficiency':
            assert changed[onset]['efficiency'] < healthy[onset]['efficiency']
            assert changed[24]['efficiency'] < healthy[24]['efficiency']
        else:
            assert changed[onset]['temperature_c'] > healthy[onset]['temperature_c']
            assert all(a['net_kwh'] == b['net_kwh'] for a, b in zip(healthy, changed, strict=True))
        results.append(dict(mechanism=mechanism, season=season, onset=onset, parameter=factor,
                            layer=layer, status='PASS', trace=changed))
        print(layer, mechanism, 'PASS', flush=True)
    assert all(run(season) == control for season, control in controls.items())
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), config=config, fixture=fixture,
                  controls=controls, results=results, healthy_replay_exact_after_injections=True)
    (ROOT / 'reports/setup/degradation_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
