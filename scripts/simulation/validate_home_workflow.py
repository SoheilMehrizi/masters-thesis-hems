"""Run reproducible paired whole-home development cases, preserving failures."""
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

from hems_sim.paths import ROOT
from hems_sim.experiments.home_runtime import run_home, METHODS
from hems_sim.experiments.home_study import paired_summary


def source_digest():
    paths = sorted((ROOT / 'src/hems_sim').rglob('*.py'))
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--matrix', action='store_true', help='All supported methods and device/failure scenarios')
    parser.add_argument('--resume', action='store_true', help='Reuse only identical source/assignment receipts')
    args = parser.parse_args()
    runs = ROOT / 'outputs/whole_home_runs'
    runs.mkdir(parents=True, exist_ok=True)
    provenance = source_digest()
    if args.matrix:
        fixtures = [('development', 4344, name) for name in (
            'healthy', 'cooling_capacity', 'ev_power', 'pv_output', 'battery_discharge', 'battery_efficiency',
            'battery_capacity', 'cooling_and_battery', 'pv_overforecast', 'fixed_load_underforecast',
            'occupied_temperature_update', 'earlier_ev_deadline', 'no_delivery', 'stale_plan')]
        fixtures += [('fit', 240, 'heating_capacity'), ('calibration', 2568, 'healthy'), ('fit', 240, 'heating_and_ev')]
        # Baseline/ablation pairs cover common nominal, thermal and EV tasks.
        roster = [(split, start, scenario, method) for split, start, scenario in fixtures
                  for method in (METHODS if scenario in ('healthy', 'cooling_capacity', 'heating_capacity', 'ev_power') else ('full',))]
    else:
        roster = [('development', 4344, scenario, method) for scenario in ('healthy', 'cooling_capacity')
                  for method in ('full', 'diagnosis_free', 'optimizer_only', 'rule_based', 'no_twin_ranking')]
    assignments = []
    for split, start, scenario, method in roster:
        settings = dict(split=split, start=start, scenario=scenario, method=method, seed=2022, transitions=32)
        identity = hashlib.sha256(json.dumps({'source': provenance, **settings}, sort_keys=True).encode()).hexdigest()
        path = runs / (identity + '.json')
        try:
            if args.resume and path.exists():
                result = json.loads(path.read_text())
            else:
                result = run_home(**settings)
                path.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
            assert result['held_out_used'] is False
            assert result['metrics']['authority_violation_intervals'] == 0
            assert all(row['settled']['step'] == row['step'] + 1 for row in result['rows'])
            assert all(row['settled']['meter_source_step'] == row['step'] for row in result['rows'])
            # Every signed meter participates in AC bus reconciliation.
            balances = []
            for row in result['rows']:
                m = dict(row['settled']['meters'])
                expected = sum(m[key] for key in ('heating_kwh', 'cooling_kwh', 'battery_terminal_kwh',
                               'fixed_load_kwh', 'dhw_kwh', 'ev_grid_kwh')) - m['pv_kwh']
                balances.append(abs(m['grid_kwh'] - expected))
            assert max(balances) < 1e-5
            predictions = [abs(row['thermal_prediction_c'] - row['settled']['temperature_c'])
                           for row in result['rows'] if row['scored']]
            if scenario == 'healthy':
                assert max(predictions) < 1e-4
            activity = {key: sum(abs(row['action'][key]) > 1e-8 for row in result['rows'] if row['scored'])
                        for key in ('hvac', 'battery', 'ev')}
            row = settings | {'status': 'completed', 'metrics': result['metrics'], 'activity_intervals': activity,
                              'source_sha256': provenance, 'run': str(path.relative_to(ROOT)),
                              'max_ac_bus_residual_kwh': max(balances),
                              'model_calls': sum(len(d['model_events']) for d in result['decisions']),
                              'diagnosed_cause_sets': sorted({tuple(d['following_diagnosis']['causes'])
                                  for d in result['decisions'] if d.get('following_diagnosis') and
                                  d['following_diagnosis']['status'] == 'hypothesis'})}
            print(split, scenario, method, result['metrics'], flush=True)
        except Exception as error:
            row = settings | {'status': 'failed', 'error': type(error).__name__ + ': ' + str(error),
                              'source_sha256': provenance}
            print('FAILED', split, scenario, method, row['error'], flush=True)
        assignments.append(row)
        report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), source_sha256=provenance,
                      scope='paired scripted development trajectories; provisional diagnosis, no held-out claims',
                      held_out_used=False, assigned=len(roster), completed_assignments=len(assignments),
                      assignments=assignments, comparisons=paired_summary(assignments),
                      unsupported_contrasts=['active_vs_passive', 'multi_step_vs_single_action',
                                             'paper_reproduction_on_new_sensor_contract', 'live_model_backbones'],
                      final_recovery_success_rate=None)
        (ROOT / 'reports/setup/whole_home_development_validation.json').write_text(
            json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    if any(row['status'] == 'failed' for row in assignments):
        raise SystemExit('Some assigned runs failed; retained in the report')


if __name__ == '__main__':
    main()
