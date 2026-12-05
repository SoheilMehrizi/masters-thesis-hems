"""Reduce a development campaign to compact analysis tables for the results notebook.

A full campaign (170k runs with per-hour rows and decisions) is too large to version.
This script scores every run once with the P8.12 formula scorer and writes:

* <prefix>_runs.csv.gz       one row per assigned run (failed runs included), scored metrics,
                             gate-outcome categories, oracle-witness cohort label
* <prefix>_diagnosis.csv.gz  one row per post-onset diagnosed hour of the diagnoser studies
* <prefix>_extras.json       action-change shares, H-S1 plan-stop reasons, example trajectories,
                             probe-eligibility set, code provenance

Held-out data are never read: the campaign itself only contains development runs.

    python scripts/simulation/summarize_campaign.py outputs/campaign/campaign_v3 reports/experiments/campaign_v3
    python scripts/simulation/summarize_campaign.py reports/experiments/campaign_v2_runs.jsonl.gz <prefix>
"""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT
from hems_sim.evaluation.scorer import Deadline, Episode, Interval, RecoveryParameters, verified_recovery
from hems_sim.evaluation.diagnostic_metrics import gate_interventions, gate_outcomes, time_to_supported_diagnosis

REFERENCE = 'resstock-amy2018-2021-release-1-102040'
# Draft endpoint parameters (docs/research/P8_PROTOCOL_DRAFT.md section 3, pending approval).
WINDOW_H, EV_TOLERANCE_KWH, EV_CAPACITY_KWH = 3, .01, 40.

HYPOTHESIS_CAUSES = {
    'nominal': (), 'heating-half': ('heating_capacity',), 'cooling-half': ('cooling_capacity',),
    'ev-half': ('ev_power',), 'battery-discharge-quarter': ('battery_discharge',),
    'battery-efficiency-loss': ('battery_efficiency',), 'thermal-offset': ('thermal_model_mismatch',),
    'heat-and-ev': ('heating_capacity', 'ev_power'), 'cool-and-battery': ('cooling_capacity', 'battery_efficiency')}
# family, true equipment cause set after onset (None = not representable in the catalogue)
SCENARIO_INFO = {
    'healthy': ('healthy', ()),
    'heating_capacity': ('equipment, catalogue', ('heating_capacity',)),
    'cooling_capacity': ('equipment, catalogue', ('cooling_capacity',)),
    'ev_power': ('equipment, catalogue', ('ev_power',)),
    'battery_discharge': ('equipment, catalogue', ('battery_discharge',)),
    'battery_efficiency': ('equipment, catalogue', ('battery_efficiency',)),
    'heating_and_ev': ('simultaneous, catalogue', ('ev_power', 'heating_capacity')),
    'cooling_and_battery': ('simultaneous, catalogue', ('battery_efficiency', 'cooling_capacity')),
    'sequential_heating_then_ev': ('cascading, catalogue', ('ev_power', 'heating_capacity')),
    'intermittent_ev_power': ('intermittent, catalogue', ('ev_power',)),
    'unmodeled_ev_power': ('equipment, off-catalogue severity', ('ev_power',)),
    'heating_capacity_065': ('equipment, off-catalogue severity', ('heating_capacity',)),
    'cooling_capacity_035': ('equipment, off-catalogue severity', ('cooling_capacity',)),
    'battery_discharge_040': ('equipment, off-catalogue severity', ('battery_discharge',)),
    'battery_efficiency_090': ('equipment, off-catalogue severity', ('battery_efficiency',)),
    'pv_output': ('equipment, outside catalogue', None),
    'battery_capacity': ('equipment, outside catalogue', None),
    'temperature_sensor_bias': ('sensor fault, outside catalogue', None),
    'pv_overforecast': ('forecast error', ()),
    'fixed_load_underforecast': ('forecast error', ()),
    'occupied_temperature_update': ('preference drift', ()),
    'earlier_ev_deadline': ('preference drift', ()),
    'no_delivery': ('delivery failure', ()),
    'stale_plan': ('delivery failure', ()),
}
SEQUENTIAL_SECOND_FAULT_H = 4  # sequential_heating_then_ev: EV fault starts at onset + 4 h
DIAGNOSERS = ('full', 'rule_diagnosis', 'bayesian_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
              'agentic_fdd_diagnosis', 'full_robust', 'full_active')
DIAGNOSIS_STUDIES = ('main', 'realistic', 'robustness', 'sensor_aware', 'houses', 'ablation', 'h4')
PASSIVE_GAP = ('abstain', 'confounded', 'unknown')
SEASONS = ('winter', 'winter', 'spring', 'spring', 'spring', 'summer', 'summer', 'summer',
           'autumn', 'autumn', 'autumn', 'winter')


def season(start):
    month = int(np.searchsorted(np.cumsum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]) * 24, start, side='right'))
    return SEASONS[min(11, month)]


def truth_at(scenario, local, onset):
    """True equipment cause set at a given hour (None = not representable)."""
    truth = SCENARIO_INFO[scenario][1]
    if local < onset:
        return ()
    if scenario == 'sequential_heating_then_ev' and local < onset + SEQUENTIAL_SECOND_FAULT_H:
        return ('heating_capacity',)
    return truth


def time_zero(run):
    return (run.get('evaluator') or {}).get('handover_step') or run['onset_step']


def scorer_parameters(run):
    horizon = sum(1 for r in run['rows'] if r['scored'] and r['local'] >= time_zero(run))
    return RecoveryParameters(window_steps=WINDOW_H, cutoff_step=horizon - WINDOW_H, horizon_steps=horizon,
                              ev_tolerance_kwh=run.get('ev_tolerance_kwh') or EV_TOLERANCE_KWH)


def scored_episode(run):
    origin = time_zero(run)
    scored = [r for r in run['rows'] if r['scored'] and r['local'] >= origin]
    intervals = tuple(Interval(r['local'] - origin, 1., r['comfort'] <= 1e-9) for r in scored)
    capacity = run.get('ev_capacity_kwh') or EV_CAPACITY_KWH
    target = run['contract']['ev_target_soc'] * capacity
    deadlines = tuple(Deadline(r['local'] - origin, target, target - r['ev_shortfall'])
                      for r in scored if r['ev_shortfall'] is not None)
    return Episode(intervals, deadlines, method_status=run['status'], original_contract_retained=True,
                   metadata=dict(preference_change=len(run.get('contract_history') or []) > 1))


def iterate(source):
    source = Path(source)
    if source.is_dir():
        for path in sorted(source.glob('*.json')):
            if path.name == 'campaign_manifest.json':
                continue
            yield json.loads(path.read_text(encoding='utf-8'))
    else:
        with gzip.open(source, 'rt', encoding='utf-8') as handle:
            for line in handle:
                yield json.loads(line)


def is_reference(run):
    """campaign_v2 left the reference house's building empty; campaign_v3 records its ID."""
    return run.get('building') in (None, '', REFERENCE)


def window_of(run):
    return f"{run['split']}:{run['start']}"


def run_record(run, cohort_v3):
    building = run.get('building') or REFERENCE
    base = {k: run.get(k) for k in ('id', 'study', 'split', 'start', 'seed', 'scenario', 'method', 'tariff',
                                    'onset_step', 'status', 'condition', 'variant')}
    base['condition'] = base['condition'] or 'clean'
    base['variant'] = base['variant'] or ''
    base.update(building=building, climate=run.get('climate') or 'mild (CA)', window=window_of(run),
                season=season(run['start']), family=SCENARIO_INFO[run['scenario']][0],
                wall_seconds=run.get('wall_seconds'),
                handover_step=(run.get('evaluator') or {}).get('handover_step'))
    entry = cohort_v3.get((base['condition'], None if is_reference(run) else run['building'], run['start'], run['seed'], run['scenario']))
    base['violating_at_handover'] = (float(entry['violating_at_handover'])
                                     if entry is not None and run['study'] == 'handover_v3' else np.nan)
    if run['status'] != 'completed':
        base.update(error=run.get('error'), restored=0.)
        return base
    m = run['metrics']
    scored = [r for r in run['rows'] if r['scored']]
    shortfalls = [r['ev_shortfall'] for r in run['rows'] if r['ev_shortfall'] is not None]
    stats = run.get('plan_stats') or {}
    base.update(
        comfort_dh=m['comfort_degree_hours'], comfort_intervals=m['comfort_violation_intervals'],
        cost_raw=m['energy_cost'], cost=m.get('energy_cost_terminal_adjusted', m['energy_cost']),
        import_kwh=m['import_kwh'], physical_violations=m['physical_violation_intervals'],
        authority_violations=m['authority_violation_intervals'], fallback_intervals=m['fallback_intervals'],
        restored=float(verified_recovery(scored_episode(run), scorer_parameters(run))),
        restored_to_end=float(bool(m['observed_contract_restored'])),
        ev_shortfall_kwh=max(shortfalls) if shortfalls else np.nan,
        ev_deadline_met=float(max(shortfalls) <= (run.get('ev_tolerance_kwh') or EV_TOLERANCE_KWH))
        if shortfalls else np.nan,
        ev_target=run['contract']['ev_target_soc'], ev_deadline=run['contract']['ev_deadlines'][0],
        peak_import_kwh=sum(max(r['grid'], 0) for r in scored if (r['price'] or 0) > .2),
        decision_ms=1000 * float(np.mean([r['elapsed'] for r in scored])) if scored else np.nan,
        plans_issued=stats.get('issued', np.nan), committed_steps=stats.get('committed_steps', np.nan),
        probes_used=run.get('probes_used'),
        model_events=sum(d.get('model_events') or 0 for d in run['decisions']))
    gates = gate_outcomes(run['decisions'])
    if gates is not None:
        base.update({f'gate_{k}': v for k, v in gates.items()})
    base['gate_rejections'] = sum(gate_interventions(run['decisions']).values())
    onset = run['onset_step']
    truth = SCENARIO_INFO[run['scenario']][1]
    if truth:
        hit = time_to_supported_diagnosis(run['decisions'], truth, onset)
        base['ttd_reached'] = float(hit is not None)
        base['ttd_hours'] = hit if hit is not None else np.nan
    base['passive_gap'] = float(any(d['local'] >= onset and d['status'] in PASSIVE_GAP for d in run['decisions']))
    return base


def diagnosis_rows(run):
    if (run['status'] != 'completed' or run['method'] not in DIAGNOSERS
            or run['study'] not in DIAGNOSIS_STUDIES):
        return []
    names = list(HYPOTHESIS_CAUSES)
    onset = run['onset_step']
    out = []
    for d in run['decisions']:
        if d['status'] is None or d['local'] < onset:
            continue
        truth = truth_at(run['scenario'], d['local'], onset)
        causes = tuple(sorted(d['causes'] or ()))
        emitted = d['status'] == 'hypothesis'
        klass = d.get('equivalence_class') or []
        p = d.get('probabilities')
        top_prob = top_correct = np.nan
        if p and len(p) >= len(names) and truth is not None:
            top = int(np.argmax(p))
            top_causes = tuple(sorted(HYPOTHESIS_CAUSES[names[top]])) if top < len(names) else None
            top_prob, top_correct = float(max(p)), float(top_causes is not None and top_causes == tuple(sorted(truth)))
        out.append(dict(
            study=run['study'], method=run['method'], variant=run.get('variant') or '',
            condition=run.get('condition') or 'clean', building=run.get('building') or REFERENCE,
            scenario=run['scenario'], family=SCENARIO_INFO[run['scenario']][0], window=window_of(run),
            season=season(run['start']), seed=run['seed'], local=d['local'], status=d['status'],
            emitted=emitted, representable=truth is not None,
            correct=bool(emitted and truth is not None and causes == tuple(sorted(truth))),
            correct_or_withheld=bool((truth is None and not (emitted and causes))
                                     or (truth is not None and emitted and causes == tuple(sorted(truth)))),
            false_alarm=bool(emitted and truth == () and causes != ()),
            truth_in_class=bool(truth is not None and any(
                tuple(sorted(HYPOTHESIS_CAUSES.get(n, ('?',)))) == tuple(sorted(truth)) for n in klass)),
            class_size=len(klass), unverified=len(d.get('unverified') or []),
            top_prob=top_prob, top_correct=top_correct))
    return out


def oracle_source(row):
    """The study whose oracle-witness run labels this episode's recoverability."""
    study, condition, building = row['study'], row['condition'], row['building']
    if study in ('main', 'robustness', 'sensor_aware', 'onset', 'houses', 'realistic', 'handover_v3',
                 'handover', 'handover_v2'):
        return study
    if building != REFERENCE:
        return 'houses' if condition == 'clean' else None
    if condition == 'clean':
        return 'main'
    if condition == 'realistic':
        return 'realistic'
    return 'robustness'


def add_cohorts(frame):
    frame = frame.copy()
    frame['oracle_study'] = frame.apply(oracle_source, axis=1)
    keys = ['oracle_study', 'condition', 'window', 'seed', 'scenario', 'onset_step', 'building']
    oracle = (frame[frame.method == 'oracle_witness'].assign(oracle_study=lambda t: t.study)
              .drop_duplicates(keys).set_index(keys)['restored'].rename('oracle_restored'))
    frame = frame.join(oracle, on=keys)

    def cohort(row):
        family = row['family']
        if family == 'healthy':
            return 'healthy'
        if family == 'delivery failure':
            return 'delivery failure (controller-independent)'
        if family == 'preference drift':
            return 'preference change'
        if family in ('equipment, outside catalogue', 'sensor fault, outside catalogue'):
            return 'unknown cause'
        if pd.isna(row['oracle_restored']):
            return 'unassessed'
        return 'reactive, recoverable' if row['oracle_restored'] == 1 else 'reactive, infeasible'
    frame['cohort'] = frame.apply(cohort, axis=1)
    frame['verified_recovery'] = np.where(frame['cohort'] == 'reactive, recoverable', frame['restored'], np.nan)
    return frame


TRAJECTORIES = (('main', 'heating_capacity_065', 'development:984'), ('main', 'ev_power', 'development:4344'),
                ('realistic', 'heating_capacity', 'development:984'),
                ('main', 'sequential_heating_then_ev', 'development:984'))
TRAJECTORY_METHODS = ('full', 'diagnosis_free', 'rule_based', 'adaptive_model', 'oracle_witness')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', help='campaign folder or packed .jsonl.gz')
    parser.add_argument('prefix', help='output prefix, e.g. reports/experiments/campaign_v3')
    args = parser.parse_args()
    cohort_v3 = {(e['condition'], e['building'], e['start'], e['seed'], e['scenario']): e
                 for name in ('handover_cohort_v3.json', 'handover_cohort_v3_test.json')
                 if (ROOT / 'configs/simulation' / name).exists()
                 for e in json.loads((ROOT / 'configs/simulation' / name).read_text())['entries']}
    records, diagnosis = [], []
    actions = {}  # main-study scored actions per (method, window, seed, scenario)
    plan_stops = defaultdict(Counter)
    trajectories = []
    codes = Counter()
    for count, run in enumerate(iterate(args.source), 1):
        records.append(run_record(run, cohort_v3))
        diagnosis.extend(diagnosis_rows(run))
        codes[json.dumps(run.get('code'), sort_keys=True)] += 1
        if run['status'] != 'completed':
            continue
        key = (window_of(run), run['seed'], run['scenario'])
        if run['study'] == 'main' and is_reference(run):
            actions[(run['method'],) + key] = [json.dumps(r['action'], sort_keys=True)
                                               for r in run['rows'] if r['scored']]
        if run['method'] == 'full_conditional':
            plan_stops[run.get('condition') or 'clean'].update((run.get('plan_stats') or {}).get('replans') or {})
        if (run['seed'] == 2022 and is_reference(run) and run['method'] in TRAJECTORY_METHODS
                and (run['study'], run['scenario'], window_of(run)) in TRAJECTORIES
                and (run.get('condition') or 'clean') in ('clean', 'realistic')):
            trajectories.append(dict(study=run['study'], scenario=run['scenario'], window=window_of(run),
                                     method=run['method'], condition=run.get('condition') or 'clean',
                                     onset=run['onset_step'], contract=run['contract'],
                                     rows=[{k: r[k] for k in ('local', 'temperature', 'ev_soc', 'ev_connected',
                                                              'battery_soc', 'comfort', 'outdoor', 'price')}
                                           for r in run['rows']]))
        if count % 10000 == 0:
            print(count, 'runs read', flush=True)
    frame = add_cohorts(pd.DataFrame(records))
    prefix = Path(args.prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(f'{prefix}_runs.csv.gz', index=False, compression='gzip')
    pd.DataFrame(diagnosis).to_csv(f'{prefix}_diagnosis.csv.gz', index=False, compression='gzip')
    change = {}
    for (method, *key), sequence in actions.items():
        if method == 'full':
            continue
        reference = actions.get(('full', *key))
        if reference:
            pair = change.setdefault(method, [0, 0])
            pair[0] += sum(a != b for a, b in zip(sequence, reference))
            pair[1] += min(len(sequence), len(reference))
    extras = dict(action_change_share={m: c / t for m, (c, t) in change.items() if t},
                  plan_stops={k: dict(v) for k, v in plan_stops.items()},
                  trajectories=trajectories,
                  code_versions=[dict(code=json.loads(k), runs=v) for k, v in codes.items()],
                  source=str(args.source), runs=len(frame), diagnosis_hours=len(diagnosis))
    Path(f'{prefix}_extras.json').write_text(json.dumps(extras, default=float), encoding='utf-8')
    print(f'{len(frame)} runs ({int((frame.status != "completed").sum())} not completed), '
          f'{len(diagnosis)} diagnosis hours -> {prefix}_*', flush=True)


if __name__ == '__main__':
    main()
