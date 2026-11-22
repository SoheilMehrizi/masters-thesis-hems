"""Check recovered ratings across windows; does not reproduce annual sizing."""
import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration, make_environment


def main():
    reference = json.loads((ROOT / 'data/recovered/frozen_alameda/sizing.json').read_text())
    fields = {
        'cooling_device': ['nominal_power'],
        'heating_device': ['nominal_power'],
        'dhw_device': ['nominal_power'],
        'electrical_storage': ['nominal_power', 'capacity'],
        'pv': ['nominal_power'],
    }
    checks = []
    for start, end in [(0, 72), (4344, 4416), (8687, 8759)]:
        config = configuration()
        config.update(simulation_start_time_step=start, simulation_end_time_step=end)
        env = make_environment(config, thermal=True)
        try:
            for reset in range(3):
                env.reset(seed=config['random_seed'])
                actual = {
                    name: {field: float(getattr(getattr(env.buildings[0], name), field))
                           for field in names}
                    for name, names in fields.items()
                }
                matches = all(
                    value == reference['devices'][name][field]
                    for name, values in actual.items() for field, value in values.items()
                )
                checks.append(dict(window=[start, end], reset=reset, ratings=actual,
                                   status='PASS' if matches else 'FAIL'))
                # Exercise the environment between resets, including LSTM warm-up.
                for _ in range(end - start):
                    actions = [[0.0 for _ in names] for names in env.action_names]
                    _, _, terminated, truncated, _ = env.step(actions)
                    if terminated or truncated:
                        break
        finally:
            env.close()
    result = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), checks=checks,
                  scope='Recovered frozen ratings at initialization/reset across seasonal windows.',
                  limitation='Annual autosizing and PV profile reproduction remain unverified.')
    path = ROOT / 'reports/setup/frozen_sizing_checks.json'
    path.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'{sum(c["status"] == "PASS" for c in checks)}/{len(checks)} checks passed; {path}')
    return all(c['status'] == 'PASS' for c in checks)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
