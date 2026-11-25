"""Fit the nominal scheduling approximation and audit it on a disjoint window."""

import hashlib
import json
from dataclasses import asdict, replace

import numpy as np
from scipy.optimize import lsq_linear

from hems_sim.controllers.rule_based import HVAC, OUTDOOR, TEMPERATURE
from hems_sim.simulation.benchmark_records import observation_view
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from validate_mpc import MODEL


COMMANDS = (0.0, 0.25, -0.25, 0.5, -0.5)
WARMUP = 14
MATCHED_COMMANDS = (0.0, 0.3, -0.3)


def collect(config, start, transitions, seed, command, *, include_clock=False, include_settled=False):
    """Run an isolated fixed-command fixture and pair only settled samples."""
    if isinstance(command, tuple) and len(command) != transitions:
        raise ValueError('Expected one requested HVAC command per interval')
    env = make_environment({**config, 'simulation_start_time_step': start,
                            'simulation_end_time_step': start + transitions, 'random_seed': seed})
    try:
        assert env.seconds_per_time_step == 3600
        obs, _ = env.reset(seed=seed)
        names, = env.action_names
        channels, = env.observation_names
        space, = env.action_space
        building, = env.buildings
        assert not env._robustness_service.enabled
        samples = []
        for local in range(transitions):
            current = observation_view(channels, obs[0])
            requested = command[local] if isinstance(command, tuple) else command
            # Capture the optional signals before stepping the plant. These
            # samples describe the previous completed interval only.
            if include_settled and local >= WARMUP:
                settled = local - 1
                prior = dict(source_step=start + settled, available_at=start + local,
                             direct_w_m2=float(building.weather.direct_solar_irradiance[settled]),
                             diffuse_w_m2=float(building.weather.diffuse_solar_irradiance[settled]),
                             occupants=float(building.energy_simulation.occupant_count[settled]),
                             heating_kwh=float(building.heating_device.electricity_consumption[settled]),
                             cooling_kwh=float(building.cooling_device.electricity_consumption[settled]))
            action = [requested if name == HVAC and local >= WARMUP else 0.0 for name in names]
            assert space.contains(np.asarray(action, dtype=space.dtype))
            obs, _, done, truncated, _ = env.step([action])
            assert not truncated and bool(done) == (local == transitions - 1)
            if WARMUP <= local < transitions - 1:
                following = observation_view(channels, obs[0])
                samples.append(dict(
                    step=start + local, temperature_c=current[TEMPERATURE], outdoor_c=current[OUTDOOR],
                    next_c=following[TEMPERATURE],
                    heating_kwh=float(building.heating_device.electricity_consumption[local]),
                    cooling_kwh=float(building.cooling_device.electricity_consumption[local]),
                ))
                if include_clock:
                    samples[-1]['hour'] = int(current['hour'])
                if include_settled:
                    samples[-1].update(settled=prior, command=requested)
        return dict(start=start, seed=seed, requested_hvac=command, samples=samples)
    finally:
        env.close()


def fit(runs):
    # Fit the approved form as ΔT = leak * (outdoor - indoor) + heat * H - cool * C.
    rows = [row for run in runs for row in run['samples']]
    columns = (
        [r['outdoor_c'] - r['temperature_c'] for r in rows],
        [r['heating_kwh'] for r in rows],
        [-r['cooling_kwh'] for r in rows],
    )
    target = [r['next_c'] - r['temperature_c'] for r in rows]
    identified = [index for index, column in enumerate(columns) if np.linalg.norm(column) > 1e-8]
    matrix = np.asarray([columns[index] for index in identified]).T
    assert np.linalg.matrix_rank(matrix) == len(identified), 'Fit data cannot separate the active terms'
    result = lsq_linear(matrix, target, bounds=(
        [0 if index == 0 else 1e-8 for index in identified],
        [1 if index == 0 else np.inf for index in identified],
    ))
    assert result.success
    coefficients = [1 - MODEL.retention, MODEL.heating_c_per_kwh, MODEL.cooling_c_per_kwh]
    for index, value in zip(identified, result.x, strict=True):
        coefficients[index] = float(value)
    calibrated = replace(MODEL, version='development-linear-fit-v1', retention=1 - coefficients[0],
                         heating_c_per_kwh=coefficients[1], cooling_c_per_kwh=coefficients[2])
    return calibrated, [name for index, name in enumerate(('outdoor_loss', 'heating', 'cooling'))
                        if index not in identified]


def errors(runs, model, *, realized_power):
    one_hour, six_hour = [], []
    unavailable = 0
    predicted_in_band = observed_misses = 0
    for run in runs:
        command = run['requested_hvac']
        samples = run['samples']
        for index, row in enumerate(samples):
            temperature = row['temperature_c']
            for lead, future in enumerate(samples[index:index + 6], 1):
                # Freeze outdoor temperature at the issue observation over the horizon.
                heat = future['heating_kwh'] if realized_power else max(0.0, command) * model.heating_kw
                cool = future['cooling_kwh'] if realized_power else max(0.0, -command) * model.cooling_kw
                temperature = (model.retention * temperature + (1 - model.retention) * row['outdoor_c']
                               + model.heating_c_per_kwh * heat - model.cooling_c_per_kwh * cool)
                residual = future['next_c'] - temperature
                if lead == 1:
                    one_hour.append(residual)
                    unavailable += command != 0 and future['heating_kwh'] + future['cooling_kwh'] < 1e-6
                    if 22.5 <= temperature <= 23.5:
                        predicted_in_band += 1
                        observed_misses += not 22.5 <= future['next_c'] <= 23.5
                if lead == 6:
                    six_hour.append(residual)

    def summary(values):
        error = np.asarray(values)
        return dict(count=len(values), mae_c=float(np.abs(error).mean()), rmse_c=float(np.sqrt(np.mean(error**2))),
                    signed_mean_c=float(error.mean()), max_abs_c=float(np.abs(error).max()))

    return dict(one_hour=summary(one_hour), six_hour=summary(six_hour), nonzero_commands_without_draw=unavailable,
                one_hour_predicted_in_band=predicted_in_band, one_hour_observed_misses=observed_misses)


def matched_responses(config, start, seed):
    pairs = []
    for offset in (0, 12, 24, 36):
        idle, heating, cooling = [collect(config, start + offset, WARMUP + 2, seed, command)['samples'][0]
                                  for command in MATCHED_COMMANDS]
        assert all(row['step'] == idle['step'] and row['temperature_c'] == idle['temperature_c']
                   and row['outdoor_c'] == idle['outdoor_c'] for row in (heating, cooling))
        assert heating['heating_kwh'] > 0 and cooling['cooling_kwh'] > 0
        pairs.append(dict(step=idle['step'],
                          heating_c_per_kwh=(heating['next_c'] - idle['next_c']) / heating['heating_kwh'],
                          cooling_c_per_kwh=(idle['next_c'] - cooling['next_c']) / cooling['cooling_kwh']))
    return pairs


def main():
    path = ROOT / 'configs/simulation/benchmark_split_candidate_v1.json'
    manifest = json.loads(path.read_bytes())
    assert manifest['status'] == 'frozen-development'
    roster = split_roster(manifest)
    config = configuration()
    groups = {}
    intervals = manifest['transitions']
    for role in ('fit', 'calibration'):
        group, = [group for group in manifest['groups'] if group['split'] == role]
        for seed in manifest['seeds']:
            entry = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
            for row in range(group['start'], group['start'] + intervals + 1):
                split_access(roster, role, entry, row)
        runs = [collect(config, group['start'], intervals, seed, command)
                for seed in manifest['seeds'] for command in COMMANDS]
        matched = matched_responses(config, group['start'], manifest['seeds'][0])
        if role == 'fit':
            calibrated, unidentified = fit(runs)
            matched_model = replace(
                calibrated, version='development-linear-matched-v1',
                heating_c_per_kwh=float(np.mean([row['heating_c_per_kwh'] for row in matched])),
                cooling_c_per_kwh=float(np.mean([row['cooling_c_per_kwh'] for row in matched])),
            )
        groups[role] = dict(group_id=group['id'], start=group['start'], runs=len(runs),
                            matched_runs=len(matched) * len(MATCHED_COMMANDS), matched_responses=matched,
                            heating_samples=sum(r['heating_kwh'] > 1e-6 for run in runs for r in run['samples']),
                            cooling_samples=sum(r['cooling_kwh'] > 1e-6 for run in runs for r in run['samples']),
                            errors={name: dict(realized_power=errors(runs, model, realized_power=True),
                                               requested_power=errors(runs, model, realized_power=False))
                                    for name, model in (('original', MODEL), ('fitted', calibrated),
                                                        ('matched', matched_model))},
                            sample_sha256=hashlib.sha256(json.dumps(runs, sort_keys=True).encode()).hexdigest())
        for name, metrics in groups[role]['errors'].items():
            print(role, name, 'one-hour MAE', round(metrics['requested_power']['one_hour']['mae_c'], 3),
                  'six-hour MAE', round(metrics['requested_power']['six_hour']['mae_c'], 3), flush=True)
    report = dict(status='completed', approved_structure='2026-11-23', citylearn_commit=config['expected_commit'],
                  split_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), commands=COMMANDS,
                  seeds=manifest['seeds'], original=asdict(MODEL), candidate=asdict(calibrated),
                  matched_candidate=asdict(matched_model), unidentified=unidentified, groups=groups)
    (ROOT / 'reports/setup/mpc_thermal_calibration.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
