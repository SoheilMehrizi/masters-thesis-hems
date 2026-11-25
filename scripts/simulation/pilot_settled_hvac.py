"""Test whether prior-interval sensor proxies improve HVAC prediction."""

import hashlib
import json
from statistics import mean

import numpy as np
from scipy.optimize import lsq_linear

from hems_sim.paths import ROOT
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.environment import configuration
from calibrate_mpc import COMMANDS, WARMUP, collect
from pilot_contextual_thermal import features, nominal_power


def inputs(temperature, previous, outdoor, hour, power, settled=None):
    heat, cool = power
    base = (*features(temperature, previous, outdoor, hour), heat, -cool)
    if settled is None:
        return base
    # W/m² to kW/m² for fitting. Past heating and cooling are signed separately.
    return (*base, settled['direct_w_m2'] / 1000, settled['diffuse_w_m2'] / 1000,
            settled['occupants'], settled['heating_kwh'], -settled['cooling_kwh'])


def fit(runs, *, enriched):
    design, targets = [], []
    for run in runs:
        for previous, row in zip(run['samples'], run['samples'][1:]):
            current = row['temperature_c']
            design.append(inputs(current, previous['temperature_c'], row['outdoor_c'], row['hour'],
                                 nominal_power(row['command']), row['settled'] if enriched else None))
            targets.append(row['next_c'] - current)
    width = len(design[0])
    low = [-np.inf, 0, -.9, -np.inf, -np.inf, 0, 0, *([-np.inf] * (width - 7))]
    high = [np.inf, 1, .9, np.inf, np.inf, *([np.inf] * (width - 5))]
    fitted = lsq_linear(design, targets, bounds=(low, high))
    if not fitted.success:
        raise RuntimeError(fitted.message)
    return fitted.x.tolist()


def score(runs, coefficients, *, enriched):
    result = {1: [], 6: []}
    for run in runs:
        rows = run['samples']
        for start in range(1, len(rows)):
            issue = rows[start]
            previous, temperature = rows[start - 1]['temperature_c'], issue['temperature_c']
            settled = issue['settled'].copy() if enriched else None
            for lead, target in enumerate(rows[start:start + 6], 1):
                # All commands are fixed by the experiment before issue.
                # Future realized sensor values and power draws never enter.
                power = nominal_power(target['command'])
                x = inputs(temperature, previous, issue['outdoor_c'], issue['hour'] + lead - 1, power, settled)
                previous, temperature = temperature, temperature + float(np.dot(coefficients, x))
                if settled is not None:
                    settled.update(heating_kwh=power[0], cooling_kwh=power[1])
                if lead in result:
                    result[lead].append((temperature, target['next_c']))
    return {lead: dict(count=len(pairs), mae_c=mean(abs(p - a) for p, a in pairs),
                       predicted_in_band=sum(22.5 <= p <= 23.5 for p, _ in pairs),
                       false_in_band=sum(22.5 <= p <= 23.5 and not 22.5 <= a <= 23.5 for p, a in pairs))
            for lead, pairs in result.items()}


def main():
    raw = (ROOT / 'configs/simulation/benchmark_split_candidate_v1.json').read_bytes()
    manifest = json.loads(raw)
    roster, config = split_roster(manifest), configuration()
    steps = manifest['transitions']
    coefficients, scores = {}, {}
    for role in ('fit', 'calibration', 'development'):
        group, = (group for group in manifest['groups'] if group['split'] == role)
        start = group['start']
        # Vary actuation only on fit windows to help separate current and lagged power.
        commands = COMMANDS
        if role == 'fit':
            commands += tuple(tuple(COMMANDS[(step - WARMUP + phase) % len(COMMANDS)]
                                    for step in range(steps)) for phase in (0, 2))
        runs = []
        for seed in manifest['seeds']:
            assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
            for step in range(start, start + steps + 1):
                split_access(roster, role, assignment, step)
            runs.extend(collect(config, start, steps, seed, command, include_clock=True, include_settled=True)
                        for command in commands)
        for run in runs:
            for row in run['samples']:
                signal = row['settled']
                assert signal['source_step'] == row['step'] - 1 and signal['available_at'] == row['step']
        for name, enriched in (('public_history', False), ('settled_sensor_proxies', True)):
            if role == 'fit':
                coefficients[name] = fit(runs, enriched=enriched)
            scores.setdefault(role, {})[name] = score(runs, coefficients[name], enriched=enriched)
        print(role, scores[role], flush=True)
    receipt = dict(scope='offline simulator sensor-proxy pilot', split_sha256=hashlib.sha256(raw).hexdigest(),
                   held_out_used=False, coefficients=coefficients, scores=scores,
                   signal_delay_steps=1, sensor_proxy_fields=['direct_w_m2', 'diffuse_w_m2', 'occupants',
                                                               'heating_kwh', 'cooling_kwh'])
    (ROOT / 'reports/setup/settled_hvac_pilot.json').write_text(
        json.dumps(receipt, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
