"""Validate the nominal Reference Twin and its isolation on bounded fixtures."""

import json
import subprocess
from dataclasses import asdict, replace
from math import isclose
from unittest.mock import patch

import torch

from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from hems_sim.twins.reference import Evidence, INDOOR, MANIFEST, ReferenceTwin


def reset_witness(config, twin, start, command, fault=None):
    """Evaluator-only test using the first normalized vendor LSTM input."""
    end = start + 19
    env = make_environment(dict(config, simulation_start_time_step=start, simulation_end_time_step=end))
    try:
        env.reset(seed=config['random_seed'])
        building, = env.buildings
        charger, = building.electric_vehicle_chargers
        lower = building.dynamics.input_normalization_minimum
        upper = building.dynamics.input_normalization_maximum
        names, = env.action_names
        source = []

        def capture(_module, args):
            if not source:
                source.append(args[0].detach().clone()[0].tolist())

        hook = building.dynamics.register_forward_pre_hook(capture)
        for local in range(end - start):
            if local == 14 and fault:
                inject(building, charger, fault, 0.5, local)
            actions = [command if name == 'cooling_or_heating_device' else 0.0 for name in names]
            env.step([actions])
        hook.remove()
        assert len(source) == 1 and len(source[0]) == twin.lookback
        step = start + twin.lookback
        evidence = [
            Evidence(name, start + index + (name != INDOOR), step,
                     normalized * (high - low) + low, 'isolated simulator parity witness')
            for index, row in enumerate(source[0])
            for name, normalized, low, high in zip(twin.feature_names, row, lower, upper, strict=True)
        ]
        expected = float(building.energy_simulation.indoor_dry_bulb_temperature[twin.lookback])
        prediction = twin.predict_temperature(twin.snapshot(step, evidence))
        assert prediction.status == 'predicted'
        assert isclose(prediction.temperature_c, expected, rel_tol=0, abs_tol=1e-5)
        evaluated = float(building.energy_simulation.indoor_dry_bulb_temperature[end - start - 1])
        return evidence, dict(start=start, fault=fault, controlled_step=step, reference_c=prediction.temperature_c,
                              native_first_c=expected, plant_final_c=evaluated)
    finally:
        env.close()


def main():
    config = configuration()
    manifest = json.loads(MANIFEST.read_bytes())
    native = ROOT / config['citylearn_source']
    assert subprocess.check_output(['git', '-C', str(native), 'rev-parse', 'HEAD'], text=True).strip() == (
        manifest['citylearn_commit'])
    assert not subprocess.check_output(
        ['git', '-C', str(native), 'status', '--porcelain', '--untracked-files=no'], text=True).strip()
    rng = torch.random.get_rng_state()
    twin = ReferenceTwin()
    assert torch.equal(rng, torch.random.get_rng_state())
    nominal = twin.nominal_parameters()
    changed = twin.nominal_parameters()
    changed['hvac_heating']['nominal_power'] = 0
    changed['stationary_battery']['capacity_power_curve'][0][1] = 0
    assert twin.nominal_parameters() == nominal
    with patch('hems_sim.twins.reference.hashlib.sha256') as digest:
        digest.return_value.hexdigest.return_value = 'invalid'
        try:
            ReferenceTwin()
        except ValueError as error:
            assert 'artifact hash mismatch' in str(error)
        else:
            raise AssertionError('Accepted a mismatched frozen artifact')

    evidence, winter = reset_witness(config, twin, 0, 0.6)
    _, summer = reset_witness(config, twin, 4344, -0.6)
    _, fault = reset_witness(config, twin, 0, 0.6, fault='heating')
    assert fault['reference_c'] == winter['reference_c'] and fault['plant_final_c'] != winter['plant_final_c']
    assert twin.nominal_parameters() == ReferenceTwin().nominal_parameters() == nominal
    step = twin.lookback
    snapshot = twin.snapshot(step, evidence)
    baseline = twin.predict_temperature(snapshot)
    sparse = [item for item in evidence if item.channel in (INDOOR, 'outdoor_dry_bulb_temperature')]
    missing = twin.predict_temperature(twin.snapshot(step, sparse))
    assert missing.status == 'missing_evidence' and missing.temperature_c is None
    assert {'heating_demand', 'occupant_count'} <= {name for name, _ in missing.missing}
    assert twin.predict_temperature(twin.snapshot(0, ())).status == 'insufficient_history'
    changed = next(item for item in evidence if item.channel == INDOOR and item.step == step - 1)
    corrected = [replace(item, value=item.value + 2.0) if item == changed else item for item in evidence]
    altered = twin.predict_temperature(twin.snapshot(step, corrected))
    assert altered.temperature_c != baseline.temperature_c and altered.model_id == baseline.model_id
    future = replace(changed, available_at=step + 1, value=999.0)
    assert twin.snapshot(step, [future, *reversed(evidence)]) == snapshot
    try:
        twin.snapshot(step, [*evidence, replace(changed, value=5.0)])
    except ValueError as error:
        assert 'Conflicting' in str(error)
    else:
        raise AssertionError('Conflicting same-time input accepted')
    try:
        twin.predict_temperature(replace(snapshot, model_id='stale'))
    except ValueError as error:
        assert 'stale' in str(error)
    else:
        raise AssertionError('Stale model snapshot accepted')
    assert twin.predict_temperature(snapshot) == baseline

    report = dict(status='PASS', model_id=twin.model_id, model_manifest=manifest, nominal=nominal,
                  parity_mode='evaluator-only first LSTM window with zero recurrent state',
                  parity=[winter, summer, fault], sparse_prediction=asdict(missing),
                  correction=dict(original_c=baseline.temperature_c, updated_c=altered.temperature_c),
                  checks=['artifact integrity', 'immutable nominal parameters', 'Torch RNG isolation',
                          'first-window parity', 'plant derating isolation', 'sparse evidence abstention',
                          'warm-up abstention', 'late evidence cutoff', 'same-time conflict rejection',
                          'stale model rejection', 'observation correction and exact replay'])
    (ROOT / 'reports/setup/reference_twin_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"PASS {len(report['checks'])} checks, three isolated CityLearn witnesses", flush=True)


if __name__ == '__main__':
    main()
