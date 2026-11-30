"""Fit and independently check whole-home response candidates on approved windows.

No held-out rows are opened. This is offline fixed-action simulator validation,
not an expansion of the deployed probe policy or automatic model promotion.
"""
from dataclasses import asdict
from hashlib import sha256
import json

import numpy as np

from hems_sim.paths import ROOT
from hems_sim.controllers.rule_based import HVAC, STORAGE, CHARGER
from hems_sim.diagnosis.home import HYPOTHESES
from hems_sim.diagnosis.home_calibration import CHANNELS, fit_scales, calibrate, score
from hems_sim.simulation.environment import configuration, make_environment
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.home_observations import observe_home
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.recurrent import RecurrentThermalTwin
from hems_sim.twins.home import HomeAction, HomeTwin

CONFIG = ROOT / 'configs/simulation/notebook_study_candidate_v1.json'
DESTINATION = ROOT / 'reports/setup/home_response_calibration_validation.json'
MODELS = tuple(h for h in HYPOTHESES if h.name != 'thermal-offset')
STATES = tuple(h.name for h in MODELS)
RECIPES = {
    'nominal': (), 'heating-half': (('heating', .5),), 'cooling-half': (('cooling', .5),),
    'ev-half': (('ev_power', .5),), 'battery-discharge-quarter': (('battery_discharge', .25),),
    'battery-efficiency-loss': (('battery_efficiency', .8),),
    'heat-and-ev': (('heating', .5), ('ev_power', .5)),
    'cool-and-battery': (('cooling', .5), ('battery_efficiency', .8)),
    'unknown': (('ev_power', .7),),
}


def audit_windows(config):
    if config['test_access_enabled'] is not False or config['approval']['scope'] != 'four windows per split and bounded simulated probe policy':
        raise ValueError('Expected the approved development expansion with test access disabled')
    intervals = []
    for split, starts in config['physical_group_starts'].items():
        for start in starts:
            if type(start) is not int or not 0 <= start - config['lookback_rows']:
                raise ValueError('Invalid physical window')
            low, high = start - config['lookback_rows'], start + config['transitions'] + config['forecast_lead_rows'] + 1
            if high > 8760 or any(max(low, a) < min(high, b) for _, a, b in intervals):
                raise ValueError('Overlapping or out-of-range physical windows')
            intervals.append((split, low, high))
    if set(config['physical_group_starts']) != {'fit', 'calibration', 'development', 'test'}:
        raise ValueError('Missing split assignments')
    return intervals


def collect(split, start, seed, label):
    if split not in ('fit', 'calibration', 'development'):
        raise ValueError('Held-out execution prohibited')
    env = make_environment(dict(configuration(), simulation_start_time_step=start,
                                simulation_end_time_step=start + 33, random_seed=seed))
    samples, unsupported = [], []
    try:
        observations, _ = env.reset(seed=seed)
        reference = ReferenceTwin()
        thermal = RecurrentThermalTwin(reference, start)
        twin = HomeTwin(thermal)
        opening = observe_home(env, observations, start=start)
        for local in range(32):
            if local == 16:
                building, = env.buildings
                charger, = building.electric_vehicle_chargers
                for mechanism, factor in RECIPES[label]:
                    inject(building, charger, mechanism, factor, local)
            # Fixed, bounded system-identification schedule shared by every label.
            action = HomeAction(0., .05, 0.) if local < 14 else HomeAction(
                .4 if local % 2 == 0 else -.4, .3 if local % 2 == 0 else -.3, .3)
            predictions = {model.name: twin.predict(opening, action, model, pv_kwh=0., load_kwh=0.)
                           for model in MODELS} if local >= 16 else {}
            native = {HVAC: action.hvac, STORAGE: action.battery, CHARGER: action.ev}
            command = [native[name] for name in env.action_names[0]]
            if not env.action_space[0].contains(np.asarray(command, dtype=env.action_space[0].dtype)):
                raise ValueError('Invalid native identification command')
            observations, _, done, truncated, _ = env.step([command])
            if done or truncated:
                raise ValueError('Unexpected terminal observation')
            settled = observe_home(env, observations, start=start)
            if predictions:
                if all(prediction.supported for prediction in predictions.values()):
                    meters = dict(settled.meters)
                    observed = {channel: meters[channel] for channel in CHANNELS if channel not in ('temperature_c', 'battery_kwh')}
                    observed.update(temperature_c=settled.temperature_c,
                                    battery_kwh=settled.battery_soc * twin.nominal['stationary_battery']['capacity'])
                    samples.append(dict(source_step=opening.step, available_at=settled.step, observed=observed,
                                        predictions={name: {channel: getattr(p, channel) for channel in CHANNELS}
                                                     for name, p in predictions.items()}))
                else:
                    unsupported.append(opening.step)
            thermal.assimilate(opening, settled)
            opening = settled
        return dict(split=split, start=start, seed=seed, physical_group=f'{split}:{start}', label=label,
                    samples=samples, unsupported_steps=unsupported)
    finally:
        env.close()


def main():
    config_bytes = CONFIG.read_bytes()
    config = json.loads(config_bytes)
    windows = audit_windows(config)
    source_paths = sorted((ROOT / 'src/hems_sim').rglob('*.py')) + [__file__]
    from pathlib import Path
    source_hash = sha256(b''.join(Path(path).read_bytes() for path in source_paths)).hexdigest()
    root = ROOT / 'outputs/home_calibration' / source_hash
    root.mkdir(parents=True, exist_ok=True)
    rows, failures = [], []
    report = dict(status='collecting_fit', config_sha256=sha256(config_bytes).hexdigest(), source_sha256=source_hash,
                  approved_windows=windows, held_out_used=False, controller_activated=False,
                  states=STATES, unknown_recipe='70% EV power, outside the known catalogue',
                  scope='fixed-action joint response development calibration; exact simulator sensors',
                  record_paths=[], failures=failures,
                  excluded_mechanisms=['thermal model mismatch', 'PV and forecast causes', 'battery capacity', 'cascades'])

    def save():
        DESTINATION.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')

    for split in ('fit', 'calibration'):
        report['status'] = 'collecting_' + split
        for start in config['physical_group_starts'][split]:
            for seed in config['seeds']:
                for label in RECIPES:
                    path = root / f'{split}-{start}-{seed}-{label}.json'
                    try:
                        row = collect(split, start, seed, label)
                        path.write_text(json.dumps(row, allow_nan=False) + '\n', encoding='utf-8')
                        report['record_paths'].append(str(path.relative_to(ROOT)))
                        if not row['samples']:
                            raise ValueError('No jointly supported samples')
                        rows.append(row)
                    except Exception as error:
                        failures.append(dict(split=split, start=start, seed=seed, label=label,
                                             error=type(error).__name__ + ': ' + str(error)))
                save()
                print(f'{split} start={start} seed={seed}: {len(rows)} collected, {len(failures)} failed', flush=True)
        if split == 'fit':
            if failures:
                report['status'] = 'blocked_fit_collection'
                save()
                return
            report['parameters'] = fit_scales(rows, STATES)
            save()
    report['calibration'] = calibrate([row for row in rows if row['split'] == 'calibration'], STATES, report['parameters'])
    report['status'] = report['calibration']['status'] if not failures else 'blocked_calibration_collection'
    if report['status'] == 'candidate_pass':
        development = []
        for start in config['physical_group_starts']['development']:
            for seed in config['seeds']:
                for label in RECIPES:
                    development.append(collect('development', start, seed, label))
            print(f'development start={start} complete', flush=True)
        report['development'] = score(development, STATES, report['parameters'], report['calibration']['selected_threshold'])
        path = root / 'development.json'
        path.write_text(json.dumps(development, allow_nan=False) + '\n', encoding='utf-8')
        report['record_paths'].append(str(path.relative_to(ROOT)))
    save()
    print(report['status'], flush=True)


if __name__ == '__main__':
    main()
