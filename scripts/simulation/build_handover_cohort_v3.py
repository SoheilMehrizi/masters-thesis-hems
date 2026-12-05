"""Construct the neutral fixed-time handover cohort v3 (researcher decision 2026-12-04).

Why v3: in v2 the shared pre-handover controller was the diagnosis-free planner and
the handover was triggered by that controller's own failure, so the H1 comparator
was selected on its own failure (it restored 0 of 21 EV-trigger episodes by
construction). v3 removes both couplings:

* the prefix is the EVALUATOR-ONLY 'shared_fallback' controller (the deterministic
  best-effort fallback every method shares: comfort-first HVAC under the nominal
  model, EV charged while below target, battery idle), which is not a compared method;
* the handover is at a FIXED hour, onset + HANDOVER_DELAY_H, for every development
  fault episode, whatever happened before it. No episode is selected on any outcome.

Every compared method dispatches the recorded prefix commands up to the handover and
controls from there; the runtime certifies the identical plant state by digest. The
oracle witness later labels recoverability from that state. Whether the true state is
already outside the comfort band at the handover is recorded per entry
('violating_at_handover') for a secondary "already violating" subgroup.

Development windows by default. `--split test` builds the identical construction on the
held-out test windows for the reference house and the three held-out test houses; it runs
only under a valid protocol freeze (experiments.protocol_freeze) and writes
configs/simulation/handover_cohort_v3_test.json.
Built for the clean condition and, when configs/simulation/plant_mismatch_v1.json exists
(run calibrate_thermal_mismatch.py first), for the confirmatory 'realistic' condition.
Writes configs/simulation/handover_cohort_v3.json (v1 and v2 are kept).

    set WORKERS=8 && python scripts/simulation/build_handover_cohort_v3.py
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
          'battery_efficiency_090', 'heating_and_ev', 'cooling_and_battery', 'pv_output', 'battery_capacity',
          'temperature_sensor_bias', 'intermittent_ev_power', 'sequential_heating_then_ev')
BASE = dict(split='development', tariff='tou', onset_step=16, ev_profile='varied', transitions=32)
PREFIX_CONTROLLER = 'shared_fallback'
HANDOVER_DELAY_H = 3  # handover at local 19: three hours of fault evidence, 13 scored hours after it
VERSION = 'handover_cohort_v3'


def conditions():
    """clean, plus the confirmatory 'realistic' condition once its thermal mismatch is selected."""
    found = {'clean': {}}
    path = ROOT / 'configs/simulation/plant_mismatch_v1.json'
    if path.exists():
        bias = json.loads(path.read_text())['selected_bias']
        found['realistic'] = dict(
            observation_noise=dict(temperature_c=.1, meter_kwh=.05, soc=.01, missing_response_probability=.05),
            twin_mismatch=dict(hvac_power=1.15, ev_conversion=.9, battery_efficiency=.95), plant_thermal_bias=bias)
    return found


def build(job):
    from hems_sim.experiments.home_runtime import run_home, state_digest
    condition, building, start, seed, scenario, split = job
    options = dict(BASE, split=split, start=start, seed=seed, scenario=scenario, method=PREFIX_CONTROLLER,
                   **conditions()[condition])
    if building:
        options['building'] = building
    run = run_home(**options)
    step = BASE['onset_step'] + HANDOVER_DELAY_H
    rows = sorted(run['rows'], key=lambda r: r['local_step'])
    row = next(r for r in rows if r['local_step'] == step - 1)  # its settled state opens the handover hour
    settled = row['settled']
    low, high = run['contract']['comfort_low_c'], run['contract']['comfort_high_c']
    state = SimpleNamespace(temperature_c=settled['temperature_c'], battery_soc=settled['battery_soc'],
                            ev_soc=settled['ev_soc'], ev_connected=settled['ev_connected'], step=settled['step'])
    return dict(condition=condition, building=building, start=start, seed=seed, scenario=scenario,
                status='handover', step=step,
                violating_at_handover=not low <= settled['temperature_c'] <= high,
                temperature_c=settled['temperature_c'], ev_soc=settled['ev_soc'],
                state_digest=state_digest(state), actions=[r['action'] for r in rows if r['local_step'] < step])


def main(split_name='development'):
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    windows = split['physical_group_starts'][split_name]
    houses = [None] + [h['building'] for h in json.loads(
        (ROOT / 'configs/simulation/building_set_v1.json').read_text())['houses']
        if h['role'] == split_name and not h['building'].endswith('102040')]
    if split_name == 'test':
        from hems_sim.experiments.protocol_freeze import load_freeze
        if load_freeze() is None:
            raise SystemExit('The held-out test cohort needs a valid protocol freeze')
    jobs = [(*job, split_name) for job in product(sorted(conditions()), houses, windows, (2022, 2023), FAULTS)]
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        entries = list(pool.map(build, jobs, chunksize=2))
    cohort = dict(version=VERSION, split=split_name, status='approved construction (researcher, 2026-12-04)',
                  construction=' '.join(__doc__.split('\n\n')[1:4]).replace('\n', ' '),
                  prefix_controller=PREFIX_CONTROLLER, handover_delay_h=HANDOVER_DELAY_H,
                  base=dict(BASE, split=split_name),
                  entries=entries,
                  counts=dict(entries=len(entries),
                              violating_at_handover=sum(e['violating_at_handover'] for e in entries)))
    path = ROOT / f"configs/simulation/{VERSION}{'_test' if split_name == 'test' else ''}.json"
    path.write_text(json.dumps(cohort, indent=1) + '\n', encoding='utf-8')
    print(cohort['counts'])


if __name__ == '__main__':
    import sys
    main('test' if '--split' in sys.argv and sys.argv[sys.argv.index('--split') + 1] == 'test' else 'development')
