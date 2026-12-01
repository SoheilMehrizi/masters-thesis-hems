"""Select a larger bounded probe policy on CALIBRATION windows only (H4 follow-up).

Researcher decision 2026-12-01: the approved 2026-11-27 magnitudes were too small
to be informative (6 probes in 1,309 development hours). This script compares
candidate magnitude levels for `full_active` against the passive `full` workflow
on the 8 calibration windows of stratified_split_v2 (seed 2022, all fault and
healthy scenarios with a defined truth). Duration (1 interval), probes per episode
(3), devices per probe (1), the value-of-information selection and every safety
and authority check are unchanged; only the per-device magnitude bound varies.

Selection rule (stated before running): among levels whose calibration means of
comfort violation and EV shortfall are not worse than passive `full` (zero
margin, paired on identical episodes) and that have zero physical/authority
violations, choose the level with the highest hour-level diagnostic correctness
after onset; ties go to the smaller magnitudes. If no level is eligible, the
report says so and no policy is proposed. The output is a PROPOSAL: it does not
change the approved policy. Development and test windows are never used.

Writes reports/setup/probe_policy_calibration.json.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import os
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'scripts/simulation'))
from calibrate_workflow import TRUTH, WINDOWS  # noqa: E402

SCENARIOS = ('healthy',) + tuple(TRUTH)
LEVELS = {
    'L0_approved_2026_11_27': None,
    'L1': {'hvac': .05, 'battery': .25, 'ev': .25},
    'L2': {'hvac': .1, 'battery': .5, 'ev': .5},
    'L3': {'hvac': .2, 'battery': .75, 'ev': .75},
}
ONSET = 16


def run(job):
    from hems_sim.experiments.home_runtime import run_home
    level, start, scenario = job
    method = 'full' if level == 'passive' else 'full_active'
    result = run_home(split='calibration', start=start, seed=2022, transitions=32, tariff='tou', scenario=scenario,
                      method=method, probe_magnitudes=None if level == 'passive' else LEVELS[level])
    truth = TRUTH.get(scenario, ()) if scenario != 'healthy' else ()
    correct = total = false_alarm = 0
    for decision in result['decisions']:
        latest = decision.get('diagnosis')
        if not latest or decision.get('local_step', -1) < ONSET or not isinstance(latest, dict):
            continue
        causes = tuple(sorted(latest.get('causes') or ()))
        emitted = latest.get('status') == 'hypothesis'
        total += 1
        if truth is None:
            correct += not (emitted and causes)
        else:
            correct += emitted and causes == tuple(sorted(truth))
        false_alarm += emitted and bool(causes) and truth == ()
    metrics = result['metrics']
    return dict(level=level, start=start, scenario=scenario, comfort=metrics['comfort_degree_hours'],
                cost=metrics.get('energy_cost_terminal_adjusted', metrics['energy_cost']),
                ev_shortfall=max([r['ev_shortfall_kwh'] for r in result['rows'] if r['ev_shortfall_kwh'] is not None],
                                 default=0.),
                violations=metrics['physical_violation_intervals'] + metrics['authority_violation_intervals'],
                probes=result.get('probes_used', 0), correct=correct, hours=total, false_alarms=false_alarm)


def main():
    jobs = list(product(('passive',) + tuple(LEVELS), WINDOWS, SCENARIOS))
    workers = int(os.environ.get('WORKERS', '2'))
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(run, jobs, chunksize=2))
    summary = {}
    for level in ('passive',) + tuple(LEVELS):
        part = [r for r in rows if r['level'] == level]
        n = len(part)
        summary[level] = dict(
            magnitudes=LEVELS.get(level), episodes=n,
            comfort=sum(r['comfort'] for r in part) / n, ev_shortfall=sum(r['ev_shortfall'] for r in part) / n,
            cost=sum(r['cost'] for r in part) / n, violations=sum(r['violations'] for r in part),
            probes=sum(r['probes'] for r in part), episodes_with_probe=sum(r['probes'] > 0 for r in part),
            correctness=sum(r['correct'] for r in part) / max(1, sum(r['hours'] for r in part)),
            false_alarms=sum(r['false_alarms'] for r in part))
    base = summary['passive']
    eligible = [level for level in LEVELS
                if summary[level]['comfort'] <= base['comfort'] + 1e-9
                and summary[level]['ev_shortfall'] <= base['ev_shortfall'] + 1e-9
                and summary[level]['violations'] == 0]
    order = list(LEVELS)
    chosen = max(eligible, key=lambda level: (round(summary[level]['correctness'], 9), -order.index(level)),
                 default=None)
    report = dict(split='calibration', windows=list(WINDOWS), seed=2022, scenarios=list(SCENARIOS),
                  rule=__doc__.split('Selection rule (stated before running): ')[1].split('\n\nWrites')[0],
                  summary=summary, eligible=eligible, proposed=chosen,
                  proposed_magnitudes=LEVELS.get(chosen) if chosen else None,
                  status='proposal pending researcher approval', rows=rows)
    path = ROOT / 'reports/setup/probe_policy_calibration.json'
    path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: {m: (round(v, 4) if isinstance(v, float) else v) for m, v in s.items()}
                      for k, s in summary.items()}, indent=1))
    print('eligible:', eligible, 'proposed:', chosen)


if __name__ == '__main__':
    main()
