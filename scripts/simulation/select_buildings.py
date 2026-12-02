"""Screen the CityLearn 3.2.0 ResStock neighborhoods and draw the multi-building set.

Researcher decisions, 2026-12-02: 12 additional houses, 4 per climate
(ca_alameda = mild, tx_travis = cooling-dominated, vt_chittenden = heating-dominated);
unseen-house held-out evaluation; every calibration re-fitted per house; and this
pre-stated screen:

* thermal LSTM quality: median of CityLearn's own monthly RMSE table <= 0.8 degC;
* HVAC adequacy: the annually autosized (then frozen) heat pump meets the hourly
  thermal demand in >= 90% of the hours with heating demand AND >= 90% of the hours
  with cooling demand (capacity = nominal power x Carnot COP at the hour's outdoor
  temperature, the same model the Twin uses).

Eligible houses are drawn with numpy default_rng(2022), 4 per climate; within each
climate the first 3 drawn are development houses and the 4th is a held-out test
house. The existing Alameda house (102040) is excluded from the draw and stays the
reference development house. No controller is run here.

Writes reports/setup/building_screen.json and configs/simulation/building_set_v1.json.
"""
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import os

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT
from hems_sim.simulation.home_observations import nominal_cop

DATASETS = {'ca_alameda_county_neighborhood': 'mild (CA)', 'tx_travis_county_neighborhood': 'cooling-dominated (TX)',
            'vt_chittenden_county_neighborhood': 'heating-dominated (VT)'}
REFERENCE = 'resstock-amy2018-2021-release-1-102040'
RMSE_LIMIT, ADEQUACY_LIMIT, PER_CLIMATE, DEVELOPMENT_PER_CLIMATE, SEED = .8, .9, 4, 3, 2022


def screen(job):
    os.environ['CITYLEARN_OFFLINE'] = '1'
    from citylearn.citylearn import CityLearnEnv
    from citylearn.data import DataSet
    from pathlib import Path
    name, building = job
    schema = DataSet().get_schema(name)
    root = Path(schema['root_directory'])
    spec = schema['buildings'][building]
    data = pd.read_csv(root / spec['energy_simulation'])
    weather = pd.read_csv(root / spec['weather'])
    env = CityLearnEnv(copy.deepcopy(schema), buildings=[building], simulation_start_time_step=0,
                       simulation_end_time_step=len(data) - 1, episode_time_steps=len(data), interface='flat',
                       render_mode='none')
    b = env.buildings[0]
    outdoor = weather['outdoor_dry_bulb_temperature'].to_numpy()
    result = dict(dataset=name, climate=DATASETS[name], building=building)
    for mode, device in (('heating', b.heating_device), ('cooling', b.cooling_device)):
        parameters = dict(efficiency=device.efficiency, target_heating_temperature=device.target_heating_temperature,
                          target_cooling_temperature=device.target_cooling_temperature)
        capacity = np.array([device.nominal_power * nominal_cop(parameters, t, heating=mode == 'heating')
                             for t in outdoor])
        demand = data[f'{mode}_demand'].to_numpy()
        active = demand > 1e-6
        result[f'{mode}_kw'] = float(device.nominal_power)
        result[f'{mode}_load_mwh'] = float(demand.sum() / 1000)
        result[f'{mode}_adequacy'] = float((demand[active] <= capacity[active] + 1e-9).mean()) if active.any() else 1.
    result.update(battery_kwh=float(b.electrical_storage.capacity), pv_kw=float(b.pv.nominal_power),
                  load_mwh=float(data['non_shiftable_load'].sum() / 1000))
    env.close()
    return result


def main():
    from citylearn.data import DataSet
    errors, jobs = [], []
    for name in DATASETS:
        schema = DataSet().get_schema(name)  # downloads once, serially
        table = pd.read_csv(os.path.join(schema['root_directory'], 'dynamics_error_summary.csv'))
        errors.append(table.groupby('building_name').rmse.median().rename('lstm_rmse_median'))
        jobs += [(name, building) for building in schema['buildings']]
    with ProcessPoolExecutor(int(os.environ.get('WORKERS', '2'))) as pool:
        rows = pd.DataFrame(list(pool.map(screen, jobs, chunksize=4)))
    rows = rows.join(pd.concat(errors), on='building')
    rows['eligible'] = ((rows.lstm_rmse_median <= RMSE_LIMIT) & (rows.heating_adequacy >= ADEQUACY_LIMIT)
                        & (rows.cooling_adequacy >= ADEQUACY_LIMIT))
    rng = np.random.default_rng(SEED)
    houses = [dict(building=REFERENCE, dataset='ca_alameda_county_neighborhood', climate=DATASETS[
        'ca_alameda_county_neighborhood'], role='development', note='existing reference house, not drawn')]
    for name in DATASETS:
        pool_ = sorted(rows[(rows.dataset == name) & rows.eligible & (rows.building != REFERENCE)].building)
        if len(pool_) < PER_CLIMATE:
            raise SystemExit(f'Only {len(pool_)} eligible houses in {name}')
        drawn = list(rng.choice(pool_, size=PER_CLIMATE, replace=False))
        for i, building in enumerate(drawn):
            houses.append(dict(building=str(building), dataset=name, climate=DATASETS[name],
                               role='development' if i < DEVELOPMENT_PER_CLIMATE else 'test'))
    houses = [dict(h, **{k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in
                         rows[rows.building == h['building']].iloc[0][['lstm_rmse_median', 'heating_adequacy',
                                                                        'cooling_adequacy', 'heating_kw', 'cooling_kw',
                                                                        'battery_kwh', 'pv_kw', 'heating_load_mwh',
                                                                        'cooling_load_mwh']].items()})
              for h in houses]
    screen_report = dict(rule=__doc__.split('pre-stated screen:\n\n')[1].split('\n\nEligible')[0],
                         counts={name: dict(houses=int((rows.dataset == name).sum()),
                                            eligible=int((rows.eligible & (rows.dataset == name)).sum()))
                                 for name in DATASETS},
                         houses=json.loads(rows.to_json(orient='records')))
    (ROOT / 'reports/setup/building_screen.json').write_text(json.dumps(screen_report, indent=1) + '\n')
    building_set = dict(version='building_set_v1', citylearn='3.2.0 (fd86484b)', seed=SEED,
                        status='drawn by the researcher-approved rule of 2026-12-02',
                        selection=__doc__.split('\n\n', 1)[1].split('\n\nWrites')[0], houses=houses)
    (ROOT / 'configs/simulation/building_set_v1.json').write_text(json.dumps(building_set, indent=1) + '\n')
    print(json.dumps(screen_report['counts'], indent=1))
    print(pd.DataFrame(houses)[['building', 'climate', 'role', 'lstm_rmse_median', 'heating_adequacy',
                                'cooling_adequacy']].to_string())


if __name__ == '__main__':
    main()
