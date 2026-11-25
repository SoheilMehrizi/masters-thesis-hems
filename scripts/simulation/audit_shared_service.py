"""Probe whether the native service allocator caps realized household import."""

import json
import os

from hems_sim.simulation.environment import ROOT, configuration, load_schema


def main():
    os.environ['CITYLEARN_OFFLINE'] = '1'
    import torch
    from citylearn.citylearn import CityLearnEnv

    config = configuration()
    torch.set_num_threads(config['torch_threads'])
    torch.use_deterministic_algorithms(True)
    limit = 5.0  # Development-only probe, unrelated to final severity selection.
    results = []
    for command in (0., .6):
        schema = load_schema(config)
        building = schema['buildings'][config['building_id']]
        building['electrical_service'] = {'limits': {'total': {'import_kw': limit}}}
        env = CityLearnEnv(schema, buildings=[config['building_id']], random_seed=config['random_seed'],
                           simulation_start_time_step=0, simulation_end_time_step=48,
                           episode_time_steps=49, interface='flat', render_mode='none')
        try:
            env.reset(seed=config['random_seed'])
            plant, = env.buildings
            charger, = plant.electric_vehicle_chargers
            assert plant.electrical_service_enabled
            rows = []
            for t in range(48):
                values = {'cooling_or_heating_device': command, 'electrical_storage': 0.,
                          'electric_vehicle_storage_audit_charger': float(charger.connected_electric_vehicle is not None)}
                action = [[values[name] for name in env.action_names[0]]]
                env.step(action)
                rows.append(dict(step=t, net_kwh=float(plant.net_electricity_consumption[t]),
                                 heat_kwh=float(plant.heating_device.electricity_consumption[t]),
                                 ev_kwh=float(charger.electricity_consumption[t])))
            exceeded = [row for row in rows if row['net_kwh'] > limit + 1e-5]
            results.append(dict(hvac_command=command, rows=rows, over_limit=exceeded))
            print('HVAC', command, 'realized limit violations', len(exceeded), flush=True)
        finally:
            env.close()
    report = dict(limit_kw=limit, interval_hours=1, config=config, results=results,
                  all_runs_respect_limit=not any(run['over_limit'] for run in results))
    (ROOT/'reports/setup/shared_service_probe.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
