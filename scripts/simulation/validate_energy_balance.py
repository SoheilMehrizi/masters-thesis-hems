"""P1.8 hourly device and AC-bus accounting checks on unchanged scenarios."""
import json
import subprocess
from datetime import datetime, timezone
import numpy as np
from hems_sim.simulation.environment import ROOT, configuration, make_environment, load_schema

def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    assert subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip() == config['expected_commit']
    assert not subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True).strip()
    results = []
    for thermal in [False, True]:
        for start in [0, 4344, 8687]:
            cfg = dict(config, simulation_start_time_step=start, simulation_end_time_step=start+72)
            env = make_environment(cfg, thermal)
            rows = []
            try:
                env.reset(seed=2022)
                b = env.buildings[0]
                battery = b.electrical_storage
                for t in range(72):
                    command = 1. if t<24 else -1. if t<48 else 0.
                    before = float(battery.energy_init)
                    actions = [[command if n == 'electrical_storage' else 1. if n.startswith('electric_vehicle_storage') else 0. for n in names] for names in env.action_names]
                    _, _, done, truncated, _ = env.step(actions)
                    flow = float(battery.energy_balance[t])
                    stored = float(battery.soc[t])*battery.capacity
                    efficiency = battery.round_trip_efficiency
                    predicted = before + (flow*efficiency if flow>=0 else flow/efficiency)
                    components = {n:float(getattr(b,n).electricity_consumption[t]) for n in ['cooling_device','heating_device','dhw_device','non_shiftable_load_device','electrical_storage']}
                    ev_energy = sum(float(c.electricity_consumption[t]) for c in b.electric_vehicle_chargers or [])
                    pv = float(b.solar_generation[t])
                    net = float(b.net_electricity_consumption[t])
                    residual = net - (sum(components.values())+ev_energy+pv)
                    pv_expected = -float(b.energy_simulation.solar_generation[t])*b.pv.nominal_power/1000
                    np.testing.assert_allclose(pv,pv_expected,rtol=2e-6,atol=2e-6)
                    assert abs(residual)<1e-5, residual
                    assert abs(stored-predicted)<1e-5, (stored,predicted)
                    assert abs(flow)<=battery.nominal_power+1e-5
                    assert flow*command>=-1e-7
                    assert 0<=battery.soc[t]<=1.000001
                    if command==0: assert abs(flow)<1e-7
                    for charger in b.electric_vehicle_chargers or []:
                        energy = float(charger.electricity_consumption[t])
                        assert 0<=energy<=7.2+1e-5
                        connected = charger.past_connected_evs[t]
                        if connected is None: assert energy==0
                        else:
                            np.testing.assert_allclose(energy*charger.efficiency,connected.battery.energy_balance[t],rtol=2e-6,atol=2e-6)
                            assert 0<=connected.battery.soc[t]<=1.000001
                    assert not truncated and bool(done)==(t==71)
                    rows.append(dict(step=start+t,command=command,soc=float(battery.soc[t]),battery_kwh=flow,
                                     battery_energy_residual_kwh=stored-predicted,components=components,
                                     ev_kwh=ev_energy,pv_kwh=pv,net_kwh=net,bus_residual_kwh=residual))
                assert max(r['soc'] for r in rows)>.99
                assert min(r['soc'] for r in rows[24:48])<.01
                results.append(dict(scenario='frozen' if thermal else 'custom',window=[start,start+72],status='PASS',rows=rows))
                print('PASS',results[-1]['scenario'],start,flush=True)
            finally:
                env.close()
    load_schema(config)
    load_schema(config,True)
    (ROOT/'reports/setup/energy_balance_validation.json').write_text(json.dumps(dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(),configuration=config,results=results),indent=2),encoding='utf-8')

if __name__=='__main__':
    main()
