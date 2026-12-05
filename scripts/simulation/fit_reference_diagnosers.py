"""Fit the three reference-paper diagnosers per house (approved 2026-12-04).

FIT windows (both seeds) give the fault-free deviation sigmas and the EECL training
data; CALIBRATION windows select each method's own free parameters the way its paper
does. Development and test windows are never run.

* DBN (Mosteiro-Romero et al. 2026): thresholds k*sigma (k in 0.5, 1, 3; Eq. 3) and CPT
  case (uniform 95 %, weighted 90/30 %) chosen by average isolation accuracy, as the
  paper's sensitivity analysis selects its operational case.
* EECL (Huang et al. 2024): Algorithm 1 on fit data for epsilon in 0.001..0.005; epsilon
  chosen by sufficient isolation accuracy SIA = AIA / evidence nodes (Eq. 10, Table 5).
* Agentic FDD (Li et al.): fault-free sigma; rule thresholds 3*sigma (fixed, not tuned).

Isolation accuracy (Eqs. 7-9) is the share of post-onset hours whose diagnosed fault set
equals the injected one, averaged over the fault classes (healthy hours included as the
no-fault class).

    set WORKERS=8 && python scripts/simulation/fit_reference_diagnosers.py
Writes configs/simulation/reference_diagnosers_v1.json and reports/setup/reference_diagnosers_fit.json.
`--houses test` fits only the three held-out test houses (needs the protocol freeze; still fit and
calibration windows only) and writes reference_diagnosers_v1_test.json / reference_diagnosers_fit_test.json.
"""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')

import numpy as np  # noqa: E402

from hems_sim.paths import ROOT  # noqa: E402
from hems_sim.diagnosis.reference_baselines import (CHANNELS, CPT_CASES, THRESHOLD_MULTIPLES, DiagnosticBN,  # noqa: E402
                                                    EECL, fault_free_sigma, rank_evidence, select_evidence)

SCENARIOS = {'healthy': (), 'heating_capacity': ('heating_capacity',), 'cooling_capacity': ('cooling_capacity',),
             'ev_power': ('ev_power',), 'battery_discharge': ('battery_discharge',),
             'battery_efficiency': ('battery_efficiency',)}
EPSILONS = (.001, .002, .003, .004, .005)  # Huang et al. section 4.3.1
AFDD_MULTIPLE = 3.
ONSET = 16
VERSION = 'reference_diagnosers_v1'


def collect(job):
    """Residual rows (observed - nominal prediction for the dispatched action) of one run."""
    from hems_sim.experiments.home_runtime import run_home
    building, split, start, seed, scenario = job
    options = dict(split=split, start=start, seed=seed, scenario=scenario, transitions=32, capture_responses=True)
    if building:
        options['building'] = building
    run = run_home(**options)
    capacity = battery_capacity(run)
    rows = []
    for row in run['rows']:
        if not row['scored']:
            continue
        nominal = row['response_predictions']['nominal']
        if not nominal['supported']:
            continue
        settled = row['settled']
        meters = dict(settled['meters'])
        observed = {c: meters[c] for c in CHANNELS if c not in ('temperature_c', 'battery_kwh')}
        observed['temperature_c'] = settled['temperature_c']
        observed['battery_kwh'] = settled['battery_soc'] * capacity
        rows.append(dict(split=split, start=start, seed=seed, scenario=scenario, local=row['local_step'],
                         truth=SCENARIOS[scenario] if row['local_step'] >= ONSET else (),
                         residual=[observed[c] - nominal[c] for c in CHANNELS],
                         observed=observed, expected={c: nominal[c] for c in CHANNELS}))
    return rows


def battery_capacity(run):
    from hems_sim.simulation.buildings import building_context
    from hems_sim.twins.reference import ReferenceTwin
    house = building_context(run.get('building'))
    return ReferenceTwin(house['twin_manifest']).nominal_parameters()['stationary_battery']['capacity']


def isolation_accuracy(engine, rows):
    """Eqs. 7-9: per class (true fault set) share of hours diagnosed exactly; mean over classes."""
    by_class = {}
    for row in rows:
        result = engine.update(row['observed'], row['expected'])
        diagnosed = tuple(sorted(result['causes'])) if result['status'] == 'hypothesis' else ('<unknown>',)
        by_class.setdefault(row['truth'], []).append(diagnosed == tuple(sorted(row['truth'])))
    per_class = {'+'.join(k) or 'healthy': float(np.mean(v)) for k, v in by_class.items()}
    return float(np.mean(list(per_class.values()))), per_class


def fit_house(building, rows):
    from hems_sim.diagnosis.home import HYPOTHESES
    fit = [r for r in rows if r['split'] == 'fit']
    calibration = [r for r in rows if r['split'] == 'calibration' and (r['local'] >= ONSET or r['scenario'] == 'healthy')]
    sigma = fault_free_sigma([dict(zip(CHANNELS, r['residual'])) for r in fit if not r['truth']])
    # DBN: paper's sensitivity cases, selected on calibration windows.
    dbn_grid = []
    for multiple, case in product(THRESHOLD_MULTIPLES, CPT_CASES):
        policy = dict(sigma=sigma, threshold_multiple=multiple, cpt_case=case, leak=0.)
        aia, per_class = isolation_accuracy(DiagnosticBN(policy, HYPOTHESES), calibration)
        dbn_grid.append(dict(threshold_multiple=multiple, cpt_case=case, aia=aia, per_class=per_class))
    best = max(dbn_grid, key=lambda g: (g['aia'], -g['threshold_multiple']))
    dbn = dict(sigma=sigma, threshold_multiple=best['threshold_multiple'], cpt_case=best['cpt_case'], leak=0.,
               priors='component 2 %, control 5 %, sensor 2 %', selection=dbn_grid)
    # EECL: Algorithm 1 on fit data (post-onset hours; baseline = healthy run, same window and seed).
    faults = [s for s in SCENARIOS if s != 'healthy']
    post = [r for r in fit if r['local'] >= ONSET]
    datasets = {f: np.array([r['residual'] for r in post if r['scenario'] == f]) for f in faults}
    baseline = np.array([r['residual'] for r in post if r['scenario'] == 'healthy'])
    days = {}
    for f in faults:
        for start, seed in sorted({(r['start'], r['seed']) for r in post if r['scenario'] == f}):
            fault_day = np.array([r['residual'] for r in post if (r['scenario'], r['start'], r['seed']) == (f, start, seed)])
            base_day = np.array([r['residual'] for r in post if (r['scenario'], r['start'], r['seed'])
                                 == ('healthy', start, seed)])
            if len(fault_day) and len(fault_day) == len(base_day):
                days.setdefault(f, []).append((fault_day, base_day))
    ranked = rank_evidence(datasets, baseline)
    eecl_grid = []
    for epsilon in EPSILONS:
        structure, trace = select_evidence(ranked, days, epsilon)
        nodes = sorted({n for v in structure.values() for n in v})
        policy = dict(sigma=sigma, threshold_multiple=best['threshold_multiple'], cpt_case='uniform', leak=0.,
                      structure=structure)
        aia, per_class = isolation_accuracy(EECL(policy, HYPOTHESES), calibration)
        eecl_grid.append(dict(epsilon=epsilon, structure=structure, evidence_nodes=len(nodes), aia=aia,
                              sia=aia / max(1, len(nodes)), per_class=per_class, pn_trace=trace))
    chosen = max(eecl_grid, key=lambda g: (g['sia'], g['aia']))
    eecl = dict(sigma=sigma, threshold_multiple=best['threshold_multiple'], cpt_case='uniform', leak=0.,
                structure=chosen['structure'], epsilon=chosen['epsilon'], ranked_evidence=ranked,
                selection=[{k: v for k, v in g.items() if k != 'pn_trace'} for g in eecl_grid],
                pn_trace=chosen['pn_trace'])
    afdd = dict(sigma=sigma, threshold_multiple=AFDD_MULTIPLE)
    for policy in (dbn, eecl, afdd):
        policy['version'] = sha256(json.dumps(policy, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return dict(dbn=dbn, eecl=eecl, afdd=afdd)


def main(role='development'):
    from hems_sim.simulation.buildings import REFERENCE_BUILDING
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    houses = [h['building'] for h in json.loads(
        (ROOT / 'configs/simulation/building_set_v1.json').read_text())['houses']
        if h['role'] == role and not h['building'].endswith('102040')]
    if role == 'development':
        houses = [None] + houses
    jobs = [(b, s, start, seed, scenario) for b in houses for s in ('fit', 'calibration')
            for start in split['physical_group_starts'][s] for seed in (2022, 2023) for scenario in SCENARIOS]
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        collected = list(pool.map(collect, jobs, chunksize=2))
    by_house = {}
    for job, rows in zip(jobs, collected):
        by_house.setdefault(job[0], []).extend(rows)
    policies, receipt = {}, {}
    for building, rows in by_house.items():
        key = building or REFERENCE_BUILDING
        policies[key] = fit_house(building, rows)
        receipt[key] = dict(rows=len(rows), dbn_choice=[policies[key]['dbn']['threshold_multiple'],
                                                        policies[key]['dbn']['cpt_case']],
                            eecl_epsilon=policies[key]['eecl']['epsilon'],
                            eecl_structure=policies[key]['eecl']['structure'])
        print(key, receipt[key], flush=True)
    suffix = '_test' if role == 'test' else ''
    record = dict(version=VERSION + suffix, held_out_used=False, development_used=False, houses=policies)
    if role == 'test':
        record['note'] = ('held-out test houses, fitted after protocol_freeze_v1 by the same rules on their own '
                          'fit/calibration windows; supplements the frozen reference_diagnosers_v1.json')
    (ROOT / f'configs/simulation/{VERSION}{suffix}.json').write_text(
        json.dumps(record, indent=1, default=str) + '\n', encoding='utf-8')
    (ROOT / f'reports/setup/reference_diagnosers_fit{suffix}.json').write_text(
        json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    import sys
    main('test' if sys.argv[1:3] == ['--houses', 'test'] else 'development')
