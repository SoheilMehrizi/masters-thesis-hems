"""Choose the plant-Twin thermal mismatch for the 'thermal_mismatch' and 'realistic'
conditions (researcher decision 2026-12-04), on FIT windows only.

The condition adds a constant to the plant's normalized LSTM temperature output for the
whole episode; the Twin keeps the unbiased model. For each candidate bias this runs the
healthy diagnosis-free controller on every fit window (both seeds) of the reference house
and the 9 development houses, and measures the Twin's one-hour-ahead temperature error
(the nominal prediction issued before dispatch against the true settled temperature).
It selects the smallest bias whose pooled RMSE reaches TARGET_RMSE_C, a typical one-hour
error of a good data-driven building model (development choice, editable below).

Writes configs/simulation/plant_mismatch_v1.json.

    set WORKERS=8 && python scripts/simulation/calibrate_thermal_mismatch.py
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import math
import os

os.environ.setdefault('OMP_NUM_THREADS', '1')

from hems_sim.paths import ROOT  # noqa: E402

BIASES = (0., .005, .01, .02, .03, .05, .08)
TARGET_RMSE_C = .3
VERSION = 'plant_mismatch_v1'


def errors(job):
    from hems_sim.experiments.home_runtime import run_home
    building, start, seed, bias = job
    options = dict(split='fit', start=start, seed=seed, scenario='healthy', method='diagnosis_free',
                   tariff='tou', ev_profile='varied', plant_thermal_bias=bias or None)
    if building:
        options['building'] = building
    run = run_home(**options)
    return [row['thermal_prediction_c'] - row['settled']['temperature_c'] for row in run['rows']
            if row['scored'] and row['thermal_prediction_c'] is not None]


def main():
    split = json.loads((ROOT / 'configs/simulation/stratified_split_v2.json').read_text())
    houses = [None] + [h['building'] for h in json.loads(
        (ROOT / 'configs/simulation/building_set_v1.json').read_text())['houses']
        if h['role'] == 'development' and not h['building'].endswith('102040')]
    jobs = list(product(houses, split['physical_group_starts']['fit'], (2022, 2023), BIASES))
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        results = list(pool.map(errors, jobs, chunksize=2))
    table = {}
    for (_, _, _, bias), errs in zip(jobs, results):
        table.setdefault(bias, []).extend(errs)
    summary = {str(b): dict(rmse_c=math.sqrt(sum(e * e for e in v) / len(v)), mean_error_c=sum(v) / len(v),
                            hours=len(v)) for b, v in sorted(table.items())}
    chosen = next((b for b in BIASES if summary[str(b)]['rmse_c'] >= TARGET_RMSE_C), BIASES[-1])
    record = dict(version=VERSION, status='development selection on fit windows; pending researcher review',
                  target_rmse_c=TARGET_RMSE_C, selected_bias=chosen, candidates=summary, held_out_used=False)
    (ROOT / f'configs/simulation/{VERSION}.json').write_text(json.dumps(record, indent=1) + '\n', encoding='utf-8')
    for b, row in summary.items():
        print(f"bias {b:>6}: RMSE {row['rmse_c']:.3f} C, mean error {row['mean_error_c']:+.3f} C, {row['hours']} h")
    print('selected', chosen)


if __name__ == '__main__':
    main()
