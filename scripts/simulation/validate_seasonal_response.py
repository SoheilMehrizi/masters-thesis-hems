"""Reproduce the two Alameda pairs specified in recovered targeted.py."""
import json
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from hems_sim.simulation.environment import ROOT, configuration, rollout, load_schema

def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    assert subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() == config['expected_commit']
    assert not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    reference = json.loads((ROOT/'data/recovered/verification.json').read_text())
    results = []
    for season, start, command in [('winter', 0, .2), ('summer', 4344, -.2)]:
        cfg = dict(config, simulation_start_time_step=start, simulation_end_time_step=start+72)
        off = rollout(cfg, hvac=0., thermal=True)
        on = rollout(cfg, hvac=command, thermal=True)
        repeat = rollout(cfg, hvac=command, thermal=True)
        assert on == repeat
        assert len(off['rows']) == len(on['rows']) == 72
        a = np.array([r['internal_temperature_C'] for r in off['rows']])
        b = np.array([r['internal_temperature_C'] for r in on['rows']])
        delta = b-a
        expected = reference[f'{season}_temperature_max_delta_C']
        actual = float(abs(delta).max())
        checks = dict(reference_maximum_exact=actual == expected,
                      expected_direction=bool(delta.mean()>0 if season == 'winter' else delta.mean()<0),
                      warmup_pair_equal=bool(np.array_equal(a[:14], b[:14])),
                      repeat_exact=on == repeat,
                      prediction_visible=all(r['observed_temperature_C'] == r['internal_temperature_C'] for r in on['rows'][14:]))
        results.append(dict(season=season, window=[start,start+72], command=command,
                            expected_max_delta_C=expected, actual_max_delta_C=actual,
                            mean_on_minus_off_C=float(delta.mean()), checks=checks, off=off, on=on))
        print(season, checks, actual, flush=True)
    load_schema(config, thermal=True)
    report = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), configuration=config,
                  results=results, validator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  reference_sha256=hashlib.sha256((ROOT/'data/recovered/verification.json').read_bytes()).hexdigest(),
                  limitation='Original targeted.json trajectories are absent; reference comparison covers retained maxima and direction, not original full trajectories.')
    (ROOT/'reports/setup/seasonal_response_validation.json').write_text(json.dumps(report, indent=2, allow_nan=False, default=lambda x: x.item()), encoding='utf-8')
    return all(all(r['checks'].values()) for r in results)

if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
