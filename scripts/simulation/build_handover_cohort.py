"""Construct the common already-violating handover cohort (protocol draft section 2).

Proposed construction (pending researcher approval): for each development
(window, seed, fault scenario) the shared pre-handover controller - the nominal
diagnosis-free planner, i.e. a HEMS that does not know about the fault - runs
from the start of the episode. The handover is the first opening at or after
fault onset whose TRUE indoor temperature is outside the comfort band, provided a
full verification window still fits before the end of the episode. Every compared
method then dispatches the shared controller's recorded commands up to the
handover and controls from it, so all methods take over from the identical
violating plant state (certified by a state digest in the runtime).

Second trigger (researcher decision 2026-12-03), so EV and battery faults can enter:
the first opening at or after onset at which the EV's measured energy is at least
EV_DEFICIT_KWH below what the shared controller's own selected plan predicted for it,
in an episode whose shared run then misses an EV deadline. The handover is the earlier
of the two triggers; the trigger type is recorded.

Episodes in which the shared controller never violates in time are recorded as
'no violating handover' (prevention-type episodes, not in the reactive cohort).
This uses only the evaluator-side pre-run; no compared method's outcome is
inspected. Development windows only; the test split stays locked.

Writes configs/simulation/handover_cohort_v2.json (v1, comfort trigger only, is kept).
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os
from types import SimpleNamespace

os.environ.setdefault('OMP_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

FAULTS = ('heating_capacity', 'cooling_capacity', 'ev_power', 'unmodeled_ev_power', 'battery_discharge',
          'battery_efficiency', 'heating_capacity_065', 'cooling_capacity_035', 'battery_discharge_040',
          'battery_efficiency_090', 'heating_and_ev', 'cooling_and_battery', 'pv_output', 'battery_capacity')
BASE = dict(split='development', tariff='tou', onset_step=16, ev_profile='varied', transitions=32)
SHARED_CONTROLLER = 'diagnosis_free'
VERIFICATION_STEPS = 3
EV_DEFICIT_KWH = .5
VERSION = 'handover_cohort_v2'


def build(job):
    from hems_sim.experiments.home_runtime import run_home, state_digest
    start, seed, scenario = job
    run = run_home(start=start, seed=seed, scenario=scenario, method=SHARED_CONTROLLER, **BASE)
    low, high = run['contract']['comfort_low_c'], run['contract']['comfort_high_c']
    rows = sorted(run['rows'], key=lambda r: r['local_step'])
    decisions = {d['local_step']: d for d in run['decisions'] if 'local_step' in d}
    transitions = BASE['transitions']
    capacity = 40.0  # the synthetic EV of every package (build_building_package.SYNTHETIC)
    missed_deadline = any((r.get('ev_shortfall_kwh') or 0) > 1e-2 for r in rows)

    def fits(local):
        return local >= BASE['onset_step'] and local + VERIFICATION_STEPS <= transitions

    triggers = []
    for row in rows:
        local = row['local_step'] + 1  # the opening of the next hour is the settled state of this one
        settled = row['settled']
        if not fits(local):
            continue
        if not low <= settled['temperature_c'] <= high:
            triggers.append((local, 'comfort', row))
            break
    if missed_deadline:
        for row in rows:
            local = row['local_step'] + 1
            decision = decisions.get(row['local_step']) or {}
            chosen = next((c for c in decision.get('candidates') or []
                           if c['candidate_id'] == decision.get('selection')), None)
            settled = row['settled']
            if not fits(local) or chosen is None or not settled['ev_connected']:
                continue
            deficit = chosen['prediction']['ev_kwh'] - settled['ev_soc'] * capacity
            if deficit >= EV_DEFICIT_KWH:
                triggers.append((local, 'ev_progress', row))
                break
    if triggers:
        local, trigger, row = min(triggers, key=lambda t: t[0])
        settled = row['settled']
        state = SimpleNamespace(temperature_c=settled['temperature_c'], battery_soc=settled['battery_soc'],
                                ev_soc=settled['ev_soc'], ev_connected=settled['ev_connected'], step=settled['step'])
        actions = [r['action'] for r in rows if r['local_step'] < local]
        return dict(start=start, seed=seed, scenario=scenario, status='violating_handover', step=local,
                    trigger=trigger, temperature_c=settled['temperature_c'], ev_soc=settled['ev_soc'],
                    state_digest=state_digest(state), actions=actions)
    return dict(start=start, seed=seed, scenario=scenario, status='no_violating_handover')


def main():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    windows = split['physical_group_starts']['development']
    jobs = list(product(windows, (2022, 2023), FAULTS))
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        entries = list(pool.map(build, jobs, chunksize=2))
    cohort = dict(version=VERSION, status='approved construction (researcher, 2026-12-03)',
                  ev_deficit_kwh=EV_DEFICIT_KWH,
                  construction=' '.join(__doc__.split('\n\n')[1:3]).replace('\n', ' '), shared_controller=SHARED_CONTROLLER,
                  base=BASE, verification_steps=VERIFICATION_STEPS, entries=entries,
                  counts=dict(violating=sum(e['status'] == 'violating_handover' for e in entries),
                              no_violation=sum(e['status'] != 'violating_handover' for e in entries),
                              by_trigger={t: sum(e.get('trigger') == t for e in entries)
                                          for t in ('comfort', 'ev_progress')}))
    path = ROOT / f'configs/simulation/{VERSION}.json'
    path.write_text(json.dumps(cohort, indent=1) + '\n', encoding='utf-8')
    print(cohort['counts'])


if __name__ == '__main__':
    main()
