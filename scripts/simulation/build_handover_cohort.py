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

Episodes in which the shared controller never violates in time are recorded as
'no violating handover' (prevention-type episodes, not in the reactive cohort).
This uses only the evaluator-side pre-run; no compared method's outcome is
inspected. Development windows only; the test split stays locked.

Writes configs/simulation/handover_cohort_candidate_v1.json.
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


def build(job):
    from hems_sim.experiments.home_runtime import run_home, state_digest
    start, seed, scenario = job
    run = run_home(start=start, seed=seed, scenario=scenario, method=SHARED_CONTROLLER, **BASE)
    low, high = run['contract']['comfort_low_c'], run['contract']['comfort_high_c']
    rows = sorted(run['rows'], key=lambda r: r['local_step'])
    transitions = BASE['transitions']
    for row in rows:
        local = row['local_step'] + 1  # the opening of the next hour is the settled state of this one
        settled = row['settled']
        if local < BASE['onset_step'] or local + VERIFICATION_STEPS > transitions:
            continue
        if not low <= settled['temperature_c'] <= high:
            state = SimpleNamespace(temperature_c=settled['temperature_c'], battery_soc=settled['battery_soc'],
                                    ev_soc=settled['ev_soc'], ev_connected=settled['ev_connected'],
                                    step=settled['step'])
            actions = [r['action'] for r in rows if r['local_step'] < local]
            return dict(start=start, seed=seed, scenario=scenario, status='violating_handover', step=local,
                        temperature_c=settled['temperature_c'], state_digest=state_digest(state), actions=actions)
    return dict(start=start, seed=seed, scenario=scenario, status='no_violating_handover')


def main():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    windows = split['physical_group_starts']['development']
    jobs = list(product(windows, (2022, 2023), FAULTS))
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        entries = list(pool.map(build, jobs, chunksize=2))
    cohort = dict(version='handover_cohort_candidate_v1',
                  status='development candidate - construction pending researcher approval',
                  construction=__doc__.split('\n\n')[1].replace('\n', ' '), shared_controller=SHARED_CONTROLLER,
                  base=BASE, verification_steps=VERIFICATION_STEPS, entries=entries,
                  counts=dict(violating=sum(e['status'] == 'violating_handover' for e in entries),
                              no_violation=sum(e['status'] != 'violating_handover' for e in entries)))
    path = ROOT / 'configs/simulation/handover_cohort_candidate_v1.json'
    path.write_text(json.dumps(cohort, indent=1) + '\n', encoding='utf-8')
    print(cohort['counts'])


if __name__ == '__main__':
    main()
