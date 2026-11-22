"""Audit fixed-action replay, native exports and selected KPI definitions."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from hems_sim.experiments.runs import run_experiment, saved_runs
from hems_sim.simulation.environment import ROOT, configuration, rollout


def main():
    root = ROOT / 'outputs' / 'p19' / uuid4().hex
    config = configuration()
    results = []
    for thermal in (False, True):
        for start, command in [(0, .2), (4344, -.2), (8687, 0.)]:
            steps = 48
            paths = [run_experiment(start, steps, command, 2022, thermal, root) for _ in range(2)]
            assert paths[0] != paths[1] and set(paths) <= set(saved_runs(root))
            first, second = [json.loads(path.read_text(encoding='utf-8')) for path in paths]
            for path, run in zip(paths, (first, second)):
                manifest = json.loads(path.with_name('configuration.json').read_text(encoding='utf-8'))
                assert all(run[key] == value for key, value in manifest.items())
                assert not path.with_name('result.tmp').exists()
            for key in ('configuration', 'action_names', 'observation_names', 'rows'):
                assert first[key] == second[key], key
            cfg = dict(first['configuration'], render_mode='none')
            plain = rollout(cfg, command, thermal)
            assert plain['rows'] == first['rows']
            rows = first['rows']
            assert [r['controlled_global_step'] for r in rows] == list(range(start, start+steps))
            assert rows[-1]['terminated'] and not any(r['truncated'] for r in rows)
            left, right = [Path(run['export_directory']) for run in (first, second)]
            assert left != right
            for filename in ('exported_kpis.csv', 'exported_data_community_ep0.csv'):
                assert (left / filename).read_bytes() == (right / filename).read_bytes(), filename
            data = pd.read_csv(left / 'exported_data_community_ep0.csv')
            assert len(data) == steps
            net = data['Net Electricity Consumption-kWh'].to_numpy()
            net_index = first['observation_names'][0].index('net_electricity_consumption')
            observed_net = [r['observations'][0][net_index] for r in rows]
            # The terminal call does not advance the clock. The flat observation
            # still exposes the prior slot, while the export records the action.
            np.testing.assert_allclose(observed_net, np.r_[net[:-1], net[-2]], atol=1e-6)
            imports = np.maximum(net, 0)
            if not thermal:
                prices = pd.read_csv(ROOT / 'data/recovered/custom_alameda/synthetic_tariff.csv')
                cost = imports * prices.electricity_pricing.iloc[start:start+steps].to_numpy()
                np.testing.assert_allclose(data['Price-$'], cost, atol=1e-6)
            kpi = pd.read_csv(left / 'exported_kpis.csv').set_index('KPI')
            expected = {'energy_grid_total_import_control_kwh': imports.sum(),
                        'energy_grid_total_export_control_kwh': np.maximum(-net, 0).sum(),
                        'energy_grid_total_net_exchange_control_kwh': net.sum(),
                        'cost_total_control_eur': data['Price-$'].sum()}
            for metric, value in expected.items():
                for level, column in [('district', 'District'), ('building', config['building_id'])]:
                    np.testing.assert_allclose(kpi.loc[f'{level}_{metric}', column], value, atol=1e-5)
            results.append(dict(scenario=first['scenario'], start=start, transitions=steps, command=command,
                                run_paths=[str(p.relative_to(ROOT)) for p in paths],
                                terminal_observed_net_kwh=float(observed_net[-1]),
                                terminal_exported_net_kwh=float(net[-1]),
                                kpi_checks={k: float(v) for k, v in expected.items()}, status='PASS'))
            print('PASS', first['scenario'], start, flush=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), seed=2022,
                  citylearn_commit=config['expected_commit'], results=results)
    (ROOT / 'reports/setup/run_kpi_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
