"""Fit a public-history thermal candidate and check cross-window transfer."""

import hashlib
import json
from math import cos, pi, sin
from statistics import mean

import numpy as np
from scipy.optimize import lsq_linear

from hems_sim.controllers.mpc import Model
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import ROOT, configuration
from calibrate_mpc import COMMANDS, collect, matched_responses
from validate_mpc import MODEL


def features(temperature, previous, outdoor, hour):
    angle = 2 * pi * hour / 24
    return (1.0, outdoor - temperature, temperature - previous, sin(angle), cos(angle))


def nominal_power(command):
    return max(0.0, command) * MODEL.heating_kw, max(0.0, -command) * MODEL.cooling_kw


def candidate(runs, responses):
    heat = mean(item['heating_c_per_kwh'] for item in responses)
    cool = mean(item['cooling_c_per_kwh'] for item in responses)
    design, target = [], []
    for run in runs:
        for previous, current in zip(run['samples'], run['samples'][1:]):
            temperature = current['temperature_c']
            design.append(features(temperature, previous['temperature_c'], current['outdoor_c'], current['hour']))
            target.append(current['next_c'] - temperature - heat * current['heating_kwh'] + cool * current['cooling_kwh'])
    bounds = ([-np.inf, 0, -0.85, -np.inf, -np.inf], [np.inf, 1, .85, np.inf, np.inf])
    fit = lsq_linear(design, target, bounds=bounds)
    assert fit.success and heat > 0 and cool > 0
    return fit.x.tolist(), heat, cool


def assess(runs, fit, existing):
    output = {name: {lead: [] for lead in (1, 6)} for name in (*existing, 'public_history')}
    for run in runs:
        samples = run['samples']
        heat, cool = nominal_power(run['requested_hvac'])
        for index, initial in enumerate(samples[1:], 1):
            opening = initial['temperature_c']
            outdoor = initial['outdoor_c']
            for name, leads in output.items():
                previous, temp = samples[index - 1]['temperature_c'], opening
                for lead, actual in enumerate(samples[index:index + 6], 1):
                    if name == 'public_history':
                        coefficients, heat_gain, cool_gain = fit
                        drift = sum(a * b for a, b in zip(
                            coefficients, features(temp, previous, outdoor, initial['hour'] + lead - 1), strict=True))
                    else:
                        model = existing[name]
                        drift = (1 - model.retention) * (outdoor - temp)
                        heat_gain, cool_gain = model.heating_c_per_kwh, model.cooling_c_per_kwh
                    previous, temp = temp, temp + drift + heat * heat_gain - cool * cool_gain
                    if lead in leads:
                        leads[lead].append((temp, actual['next_c']))
    return {
        name: {lead: dict(samples=len(pairs), mae_c=mean(abs(actual - predicted) for predicted, actual in pairs),
                          max_error_c=max(abs(actual - predicted) for predicted, actual in pairs),
                          predicted_in_band=sum(22.5 <= predicted <= 23.5 for predicted, _ in pairs),
                          false_in_band=sum(22.5 <= predicted <= 23.5 and not 22.5 <= actual <= 23.5
                                            for predicted, actual in pairs))
               for lead, pairs in leads.items()}
        for name, leads in output.items()
    }


def main():
    path = ROOT / 'configs/simulation/benchmark_split_candidate_v1.json'
    split_bytes = path.read_bytes()
    split_id = hashlib.sha256(split_bytes).hexdigest()
    manifest = json.loads(split_bytes)
    baseline = (ROOT / 'reports/setup/mpc_thermal_calibration.json').read_bytes()
    baseline_record = json.loads(baseline)
    if baseline_record['split_sha256'] != split_id:
        raise ValueError('The P3.2 calibration receipt belongs to a different split')
    existing = dict(linear=MODEL, previously_fitted=Model(**baseline_record['candidate']),
                    matched_response=Model(**baseline_record['matched_candidate']))
    roster = split_roster(manifest)
    config = configuration()
    groups = {}
    for role in ('fit', 'calibration', 'development'):
        group, = [group for group in manifest['groups'] if group['split'] == role]
        start = group['start']
        steps = manifest['transitions']
        runs = []
        for seed in manifest['seeds']:
            assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
            for row in range(start, start + steps + 1):
                split_access(roster, role, assignment, row)
            runs.extend(collect(config, start, steps, seed, command, include_clock=True) for command in COMMANDS)
        if role == 'fit':
            responses = matched_responses(config, start, manifest['seeds'][0])
            fit = candidate(runs, responses)
        groups[role] = dict(start=start, metrics=assess(runs, fit, existing),
                            sample_sha256=hashlib.sha256(json.dumps(runs, sort_keys=True).encode()).hexdigest())
        for name, by_lead in groups[role]['metrics'].items():
            print(role, name, by_lead, flush=True)
    receipt = dict(scope='development pilot; no controller promotion', fit=fit, groups=groups,
                   split_sha256=split_id, compared_calibration_sha256=hashlib.sha256(baseline).hexdigest(),
                   held_out_used=False)
    output = ROOT / 'reports/setup/contextual_thermal_pilot.json'
    output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
