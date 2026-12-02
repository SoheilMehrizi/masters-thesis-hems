"""Build a self-contained simulation package for one CityLearn 3.2.0 ResStock house.

Generalizes the recovered Alameda construction (data/recovered/freeze_sizing.py and
extensions.py) to any house, without touching data/recovered:

1. official annual autosizing ONCE from all 8760 rows, then frozen (autosize off),
   with the PV generation of that sizing saved into the building data;
2. the same explicitly synthetic additions as the reference house: commuter EV
   (home 18:00-08:00, 40 kWh, arrival 30% SOC, 80% departure target, 7.2 kW charger,
   no V2G) tied to the building's hour column, and the declared TOU tariff
   (0.35 from 16:00 to 21:00, 0.18 otherwise, arbitrary currency/kWh);
3. the house's own LSTM thermal model, building data and weather, copied unchanged;
4. a hash manifest and a reference-Twin manifest for the runtime.

    python scripts/simulation/build_building_package.py <dataset> <building_id> [--out data/buildings]
    python scripts/simulation/build_building_package.py --set configs/simulation/building_set_v1.json

Outputs data/buildings/<building_id>/ and configs/simulation/buildings/<building_id>.json.

Rebuilding needs NREL-PySAM 7.1.1.post1 (official PV autosizing) and network access to
download the CityLearn datasets once. Running simulations on the packages needs
neither: equipment is frozen and every file is in the package.
"""
import argparse
import copy
import hashlib
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from hems_sim.paths import ROOT

SIZED_FIELDS = {
    'cooling_device': ['nominal_power', 'efficiency', 'target_cooling_temperature', 'target_heating_temperature'],
    'heating_device': ['nominal_power', 'efficiency', 'target_cooling_temperature', 'target_heating_temperature'],
    'dhw_device': ['nominal_power', 'efficiency'],
    'electrical_storage': ['capacity', 'nominal_power', 'efficiency', 'depth_of_discharge', 'loss_coefficient',
                           'capacity_loss_coefficient', 'power_efficiency_curve', 'capacity_power_curve'],
    'pv': ['nominal_power', 'efficiency', 'generation_mode'],
}
EV_ID, CHARGER = 'Audit_EV_1', 'audit_charger'
EV_OBSERVATIONS = ['electric_vehicle_charger_connected_state', 'connected_electric_vehicle_at_charger_battery_capacity',
                   'connected_electric_vehicle_at_charger_departure_time',
                   'connected_electric_vehicle_at_charger_required_soc_departure',
                   'connected_electric_vehicle_at_charger_soc']
SYNTHETIC = {'ev_capacity_kwh': 40, 'ev_arrival_hour': 18, 'ev_departure_hour': 8, 'ev_arrival_soc': 0.30,
             'ev_required_departure_soc': 0.80, 'charger_kw': 7.2,
             'tariff': '0.35 from 16:00 to 21:00, 0.18 otherwise; arbitrary currency/kWh'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, default=lambda x: x.tolist() if isinstance(x, np.ndarray)
                                     else str(x)) + '\n', encoding='utf-8')


def build(dataset, building, out_root):
    os.environ['CITYLEARN_OFFLINE'] = os.environ.get('CITYLEARN_OFFLINE', '0')
    from citylearn.citylearn import CityLearnEnv
    from citylearn.data import DataSet
    schema = DataSet().get_schema(dataset)
    source = Path(schema['root_directory'])
    spec = schema['buildings'][building]
    data = pd.read_csv(source / spec['energy_simulation'])
    rows = len(data)
    if rows != 8760:
        raise ValueError(f'Expected 8760 reference rows, got {rows}')
    env = CityLearnEnv(copy.deepcopy(schema), buildings=[building], simulation_start_time_step=0,
                       simulation_end_time_step=rows - 1, episode_time_steps=rows, interface='flat', render_mode='none')
    b = env.buildings[0]
    folder = out_root / building
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    metadata = {}
    for name, fields in SIZED_FIELDS.items():
        device = getattr(b, name)
        attributes = {k: getattr(device, k) for k in fields}
        metadata[name] = device.get_metadata()
        for curve in ('power_efficiency_curve', 'capacity_power_curve'):
            if curve in attributes:
                attributes[curve] = np.asarray(attributes[curve]).T.tolist()
        spec[name] = {'type': spec[name]['type'], 'autosize': False, 'attributes': attributes}
    for name in ('cooling_storage', 'heating_storage', 'dhw_storage'):
        # Thermal storages (absent in the reference house) are frozen the same way.
        if spec.get(name) and spec[name].get('autosize'):
            device = getattr(b, name)
            attributes = dict(spec[name].get('attributes') or {})
            attributes.update({k: float(getattr(device, k)) for k in ('capacity', 'loss_coefficient')})
            metadata[name] = device.get_metadata()
            spec[name] = {'type': spec[name]['type'], 'autosize': False, 'attributes': attributes}
    solar = b.energy_simulation.__getattr__('solar_generation', start_time_step=0, end_time_step=rows - 1)
    if len(solar) != rows:
        raise ValueError('PV profile length mismatch')
    data['solar_generation'] = solar
    env.close()
    data.to_csv(folder / 'building.csv', index=False)
    spec['energy_simulation'] = 'building.csv'
    shutil.copyfile(source / spec['weather'], folder / 'weather.csv')
    spec['weather'] = 'weather.csv'
    model = spec['dynamics']['attributes']['filename']
    shutil.copyfile(source / model, folder / model)

    hours = data.hour.to_numpy() % 24
    schedule = []
    for hour in hours:
        h = int(hour)
        home, incoming = h >= 18 or h < 8, h == 17
        schedule.append({'electric_vehicle_charger_state': 1 if home else (2 if incoming else 0),
                         'electric_vehicle_id': EV_ID if home or incoming else '',
                         'electric_vehicle_departure_time': (8 - h) % 24 if home else np.nan,
                         'electric_vehicle_required_soc_departure': 80.0 if home else np.nan,
                         'electric_vehicle_estimated_arrival_time': 1.0 if incoming else np.nan,
                         'electric_vehicle_estimated_soc_arrival': 30.0 if incoming or h == 18 else np.nan})
    pd.DataFrame(schedule).to_csv(folder / 'ev_schedule.csv', index=False)
    price = np.where((hours >= 16) & (hours < 21), 0.35, 0.18)
    tariff = {'electricity_pricing': price}
    for j, horizon in enumerate((6, 12, 24), 1):
        tariff[f'electricity_pricing_predicted_{j}'] = price[np.minimum(np.arange(rows) + horizon, rows - 1)]
    pd.DataFrame(tariff).to_csv(folder / 'synthetic_tariff.csv', index=False)

    schema['electric_vehicles_def'] = {EV_ID: {'include': True, 'battery': {
        'type': 'citylearn.energy_model.Battery', 'autosize': False,
        'attributes': {'capacity': 40.0, 'nominal_power': 7.2, 'initial_soc': 0.25, 'depth_of_discharge': 0.9,
                       'efficiency': 0.95}}}}
    spec['chargers'] = {CHARGER: {'type': 'citylearn.electric_vehicle_charger.Charger',
                                  'charger_simulation': 'ev_schedule.csv', 'autosize': False,
                                  'attributes': {'nominal_power': 7.2, 'efficiency': 0.95, 'charger_type': 0,
                                                 'max_charging_power': 7.2, 'min_charging_power': 0.0,
                                                 'max_discharging_power': 0.0, 'min_discharging_power': 0.0}}}
    spec['pricing'] = 'synthetic_tariff.csv'
    # HEMS scope is HVAC, battery and EV, as in the reference house (whose dataset
    # already lists dhw_storage as inactive); a house's hot-water tank stays passive.
    spec['inactive_actions'] = sorted(set(spec.get('inactive_actions') or []) | {'dhw_storage'})
    schema['actions']['electric_vehicle_storage'] = {'active': True}
    for name in EV_OBSERVATIONS + ['electricity_pricing', 'electricity_pricing_predicted_1',
                                   'electricity_pricing_predicted_2', 'electricity_pricing_predicted_3']:
        schema['observations'][name] = {'active': True, 'shared_in_central_agent': False}
    schema['buildings'] = {building: spec}
    schema['root_directory'] = None
    dump(folder / 'schema.json', schema)
    dump(folder / 'sizing.json', {'reference_rows': rows, 'building': building, 'dataset': dataset,
                                  'source': 'official annual autosizing once, before rollout', 'devices': metadata})
    dump(folder / 'provenance.json', {'official_base': dataset, 'building': building, 'synthetic': SYNTHETIC,
                                      'forecast_horizons_steps': [6, 12, 24], 'measured_ev_or_tariff': False,
                                      'builder': 'scripts/simulation/build_building_package.py'})
    files = sorted(p.name for p in folder.iterdir() if p.name != 'manifest.json')
    dump(folder / 'manifest.json', {'building': building, 'dataset': dataset,
                                    'files': {name: {'sha256': sha(folder / name)} for name in files}})
    relative = Path(os.path.relpath(folder, ROOT)).as_posix()
    config = {'version': f'{building}-reference-twin-v1', 'citylearn_commit': 'fd86484b8b438f03eb40c3ec06dc90caa349842d',
              'dataset': dataset, 'building_id': building, 'schema': f'{relative}/schema.json',
              'schema_sha256': sha(folder / 'schema.json'), 'weights_sha256': sha(folder / model),
              'package_manifest': f'{relative}/manifest.json', 'ev_definition': EV_ID, 'charger': CHARGER}
    (ROOT / 'configs/simulation/buildings').mkdir(parents=True, exist_ok=True)
    dump(ROOT / 'configs/simulation/buildings' / f'{building}.json', config)
    return config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('dataset', nargs='?')
    parser.add_argument('building', nargs='?')
    parser.add_argument('--set', help='build every house in a building-set config')
    parser.add_argument('--out', default='data/buildings')
    args = parser.parse_args()
    out_root = ROOT / args.out
    out_root.mkdir(parents=True, exist_ok=True)
    jobs = ([(h['dataset'], h['building']) for h in json.loads((ROOT / args.set).read_text())['houses']]
            if args.set else [(args.dataset, args.building)])
    for dataset, building in jobs:
        config = build(dataset, building, out_root)
        print(building, config['schema_sha256'][:12])


if __name__ == '__main__':
    main()
