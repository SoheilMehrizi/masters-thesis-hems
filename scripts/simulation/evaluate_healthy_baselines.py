"""Run the four comparable P3 EV schedules on matched healthy development windows."""

import hashlib
import json
from collections import defaultdict
from statistics import mean

from hems_sim.controllers.direct_llm import Decision, schedule
from hems_sim.controllers.makroum import orchestrate, validate_window
from hems_sim.controllers.mpc import Plan, solve
from hems_sim.controllers.mpc_validation import first_command
from hems_sim.controllers.rule_based import CHARGER, CONNECTED, EV_SOC, decide
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT, configuration
from validate_direct_llm import scripted as direct_provider
from validate_makroum import scripted as agentic_provider
from validate_mpc import MODEL, pilot


def rule_based(request):
    # No comfort contract is active in the matched EV task. HVAC and storage
    # are unavailable, so the thermostat parameters do not affect any action.
    preferences = dict(temperature_target_c=23.0, occupied_band_c=(22.5, 23.5),
                       ev_departure_step=request.ev_deadline, ev_target_soc=request.ev_target_kwh / MODEL.ev_kwh)
    measurement = {CONNECTED: float(request.intervals[0].ev_connected),
                   EV_SOC: request.ev_energy_kwh / MODEL.ev_kwh}
    commands = decide(request.step, measurement, preferences, allowed_actions=(CHARGER,))
    return Decision(Plan('rule', request), commands, '')


def committed_agentic():
    window = None
    started = False

    def dispatch(request):
        nonlocal window, started
        if not started:
            started = True
            decision, window, _ = orchestrate(request, agentic_provider)
            return decision
        return validate_window(request, window)

    return dispatch


def optimizer(request):
    plan = solve(request)
    commands, reason = first_command(request, plan)
    return Decision(plan, commands, reason)


def summarize(rows):
    energy = rows[-1]['actual_ev_kwh']
    return dict(
        departure_soc=energy / MODEL.ev_kwh,
        target_met=energy >= 32.0,
        ev_grid_kwh=sum(row['actual_charge_kwh'] for row in rows),
        household_import_kwh=sum(max(0.0, row['actual_meter_kwh']) for row in rows),
        household_export_kwh=sum(max(0.0, -row['actual_meter_kwh']) for row in rows),
        household_import_cost=sum(max(0.0, row['actual_meter_kwh']) * row['price'] for row in rows),
        ev_gross_tariff_cost=sum(row['actual_charge_kwh'] * row['price'] for row in rows),
        fallback_intervals=sum(bool(row.get('scheduling', {}).get('fallback_reason')) for row in rows),
    )


def main():
    directory = ROOT / 'configs/simulation'
    split_path = directory / 'benchmark_split_candidate_v1.json'
    healthy_path = directory / 'healthy_reference_v1.json'
    manifest, healthy = [json.loads(path.read_bytes()) for path in (split_path, healthy_path)]
    roster = split_roster(manifest)
    development, = [item for item in manifest['groups'] if item['split'] == 'development']
    assert development['start'] == next(case['start'] for case in healthy['cases'] if case['id'] == 'healthy-summer')
    results = []
    per_method = defaultdict(list)
    for case in healthy['cases']:
        start = case['start']
        for seed in manifest['seeds']:
            if start == development['start']:
                assignment = f"{development['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
                for step in range(start, start + 33):
                    split_access(roster, 'development', assignment, step)
            else:
                assert any(item['start'] <= start and start + 33 <= item['end_exclusive']
                           for item in manifest['pilot_exposures'])
            schedulers = {
                'rule-based': rule_based,
                'milp': optimizer,
                'direct-llm-scripted': lambda request: schedule(request, direct_provider),
                'el-makroum-scripted': committed_agentic(),
            }
            initial = None
            prices = None
            for method, scheduler in schedulers.items():
                rows = pilot(start, seed=seed, scheduler=scheduler, include_accounting=True)
                assert [row['step'] for row in rows] == list(range(start + 17, start + 31))
                if initial is None:
                    initial = rows[0]['opening_ev_kwh']
                    prices = [row['price'] for row in rows]
                assert initial == rows[0]['opening_ev_kwh'] and prices == [row['price'] for row in rows]
                metrics = summarize(rows)
                results.append(dict(case=case['id'], start=start, seed=seed, method=method,
                                    metrics=metrics, rows=rows))
                per_method[method].append(metrics)
                print(case['id'], seed, method, f"SOC {metrics['departure_soc']:.4f}",
                      f"cost {metrics['household_import_cost']:.4f}", flush=True)
    aggregate = {}
    for method, cases in per_method.items():
        aggregate[method] = dict(
            run_count=len(cases), deadlines_met=sum(row['target_met'] for row in cases),
            mean_departure_soc=mean(row['departure_soc'] for row in cases),
            mean_household_import_cost=mean(row['household_import_cost'] for row in cases),
            mean_ev_gross_tariff_cost=mean(row['ev_gross_tariff_cost'] for row in cases),
            mean_ev_grid_kwh=mean(row['ev_grid_kwh'] for row in cases),
            fallback_intervals=sum(row['fallback_intervals'] for row in cases),
        )
    report = dict(status='PASS', scope='healthy development EV-only; model-backed methods use scripted replies',
                  citylearn_commit=configuration()['expected_commit'], simulator_intervals=len(results) * 32,
                  scored_intervals=len(results) * 14, matched_groups=len(results) // 4, target_soc=0.8,
                  input_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (split_path, healthy_path)},
                  aggregate=aggregate, results=results)
    (ROOT / 'reports/setup/healthy_baseline_evaluation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
