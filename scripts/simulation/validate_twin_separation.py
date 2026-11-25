"""Check an equipment/candidate factorial and evaluator-only metadata isolation."""

import json
import subprocess
import sys
from dataclasses import replace
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from hems_sim.simulation.benchmark_records import EpisodeInput, EvaluatorRecord, RequestFeasibility, validate_bundle
from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.degradation import inject
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from hems_sim.twins.operational import OperationalTwin, Parameters
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.residuals import capture_predictions, digest
from hems_sim.twins.rollout import HypotheticalPlan, PlanStep, rollout
from hems_sim.twins.synchronization import BATTERY_SOC, TwinSynchronizer


ORIGIN = 17
END = 21
TRANSFER = 0.5
FACTOR = 0.8
EPISODE = 'isolation-witness'


def evaluate(reference, operational, view, version=None):
    sync = TwinSynchronizer(reference, operational, start_step=0, end_step=END, episode_id=EPISODE)
    frame = sync.sync(view, operational_version_id=version)
    plan = HypotheticalPlan(ORIGIN, 1, 'none-issued', 'fixed evaluation transfer',
                            (PlanStep(ORIGIN, TRANSFER), PlanStep(ORIGIN + 1, 0.0)))
    branch = rollout(frame, plan, reference, operational)
    provenance = capture_predictions(frame, reference, operational, forecast_version='none-issued')
    return sync, frame, branch, provenance


def plant_run(reference, operational, *, degrade, version=None):
    config = dict(configuration(), simulation_start_time_step=0, simulation_end_time_step=END)
    env = make_environment(config)
    try:
        obs, _ = env.reset(seed=config['random_seed'])
        building, = env.buildings
        charger, = building.electric_vehicle_chargers
        battery = building.electrical_storage
        names, = env.observation_names
        actions, = env.action_names
        space, = env.action_space
        data = {0: list(obs[0])}
        trace = []
        for step in range(END):
            terminal = 0.4 if step < 4 else TRANSFER if step == ORIGIN else -TRANSFER if step == ORIGIN + 2 else 0.0
            if step == ORIGIN:
                public = controller_view(step, names, data, (), ViewPolicy(14))
                original = (env.time_step, battery.soc.tobytes(), battery.power_efficiency_curve.tobytes())
                sync, frame, branch, predictions = evaluate(reference, operational, public, version)
                assert original == (env.time_step, battery.soc.tobytes(), battery.power_efficiency_curve.tobytes())
                if degrade:
                    inject(building, charger, 'battery_efficiency', FACTOR, step)
            commands = np.asarray([terminal / battery.nominal_power if name == 'electrical_storage' else 0.0
                                   for name in actions], dtype=space.dtype)
            assert space.contains(commands)
            obs, _, done, truncated, _ = env.step([commands.tolist()])
            assert not truncated and bool(done) == (step == END - 1)
            trace.append(dict(step=step, action=commands.tolist(), observed=[float(value) for value in obs[0]],
                              measured_energy_kwh=float(battery.soc[step]) * battery.capacity,
                              terminal_kwh=float(battery.energy_balance[step])))
            if not done:
                data[step + 1] = list(obs[0])
            if step == ORIGIN:
                next_view = controller_view(step + 1, names, data, (), ViewPolicy(14))
                following = sync.sync(next_view, operational_version_id=version)
                assert following.battery.measured_soc.channel == BATTERY_SOC
                assert following.battery.settled_step == ORIGIN
                assert following.battery.energy_kwh == trace[-1]['measured_energy_kwh']
        assert all(row.status == 'missing_evidence' for row in predictions)
        receipt = dict(snapshot_sha256=digest(frame), public_view=public, trace=trace,
                       reference_version=branch.reference[0].battery.version_id,
                       operational_version=branch.operational[0].battery.version_id,
                       reference_kwh=branch.reference[0].battery.energy_after_kwh,
                       operational_kwh=branch.operational[0].battery.energy_after_kwh,
                       observed_opening_kwh=frame.battery.energy_kwh,
                       observed_settled_kwh=following.battery.energy_kwh,
                       thermal_status=[row.status for row in predictions])
        return receipt
    finally:
        env.close()


def public_worker():
    """Trusted fixture worker whose stdin contains only the projected view."""
    payload = json.load(sys.stdin)
    assert set(payload) == {'view'}
    reference = ReferenceTwin()
    with TemporaryDirectory(dir=ROOT / 'outputs') as directory:
        _, frame, branch, predictions = evaluate(reference, OperationalTwin(directory), payload['view'])
    print(json.dumps(dict(state=digest(frame), rollout=digest(branch),
                          prediction_ids=[item.evidence_id for item in predictions]), sort_keys=True))


def evaluator_isolation(view):
    step = view['decision_step']
    latest = view['history'][-1]['fields']
    public = EpisodeInput(EPISODE, 'Synthetic isolation witness.', 1, (22.5, 23.5), END, 0.8, 0, END,
                          {key: entry['value'] for key, entry in latest.items()},
                          {'stationary_storage': 1.61}, ('battery_transfer',))
    feasibility = RequestFeasibility('undetermined', 0, END, 'synthetic-audit-v1',
                                    ('Private metadata variation',), ('Test provenance',))
    private = EvaluatorRecord(EPISODE, 'matched-control', ({'step': step, 'kind': 'battery_efficiency'},),
                              feasibility, 'undetermined')
    alternate = replace(private, true_events=({'step': step, 'kind': 'unrelated_truth_label'},),
                        recovery_eligibility='ineligible')
    outputs = []
    payloads = []
    for record in (private, alternate):
        validate_bundle(public, record)
        payload = json.dumps({'view': view}, sort_keys=True, allow_nan=False)
        assert not any(key in payload for key in ('true_events', 'matched_control_id', 'recovery_eligibility',
                                                   'battery_efficiency', 'unrelated_truth_label'))
        payloads.append(payload)
        process = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--public-worker'],
                                 input=payload, text=True, capture_output=True, check=True, cwd=ROOT)
        outputs.append(process.stdout)
    assert private != alternate and payloads[0] == payloads[1] and outputs[0] == outputs[1]
    return dict(public_bytes_equal=True, outputs_equal=True, output=json.loads(outputs[0]))


def main():
    config = configuration()
    source = ROOT / config['citylearn_source']
    assert subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() == (
        config['expected_commit'])
    output = ROOT / 'outputs'
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as directory:
        reference, operational = ReferenceTwin(), OperationalTwin(directory)
        nominal = operational.active_version
        candidate = operational.create_candidate(Parameters(battery_transfer_efficiency_scale=FACTOR),
                                                 evidence_ids=('independent-variant-fixture',),
                                                 decision_step=ORIGIN)
        cases = {}
        for plant in ('healthy', 'degraded'):
            for model, version in (('nominal', None), ('mismatch', candidate.version_id)):
                cases[f'{plant}_{model}'] = plant_run(reference, operational, degrade=plant == 'degraded',
                                                      version=version)
        hh, hm, dh, dm = cases.values()
        assert hh['trace'] == hm['trace'] and dh['trace'] == dm['trace']
        assert hh['trace'][:ORIGIN] == dh['trace'][:ORIGIN]
        assert [row['action'] for row in hh['trace']] == [row['action'] for row in dh['trace']]
        assert hh['observed_settled_kwh'] > dh['observed_settled_kwh']
        assert hh['public_view'] == hm['public_view'] == dh['public_view'] == dm['public_view']
        assert {case['reference_version'] for case in cases.values()} == {reference.model_id}
        assert len({case['reference_kwh'] for case in cases.values()}) == 1
        assert hh['operational_kwh'] == dh['operational_kwh'] > hm['operational_kwh'] == dm['operational_kwh']
        assert operational.active_version == nominal
        for case in cases.values():
            assert isclose(case['trace'][ORIGIN]['terminal_kwh'], TRANSFER, rel_tol=0, abs_tol=1e-6)
            case['evaluator_only_residual_kwh'] = case['observed_settled_kwh'] - case['operational_kwh']
        assert abs(hh['evaluator_only_residual_kwh']) < 2e-6
        assert abs(dm['evaluator_only_residual_kwh']) < 2e-6
        assert hm['evaluator_only_residual_kwh'] > 0 > dh['evaluator_only_residual_kwh']
        boundary = evaluator_isolation(hh['public_view'])

    checks = ['same pre-event plant prefix', 'identical commands', 'model variants preserve plant trajectory',
              'equipment loss changes settled energy', 'shared public origin', 'reference invariance',
              'candidate changes only operational prediction', 'active identity unchanged',
              'four-cell residual crossover', 'private truth mutation leaves worker output unchanged']
    report = dict(status='PASS', checks=checks, citylearn_commit=config['expected_commit'],
                  onset=ORIGIN, transfer_kwh=TRANSFER, efficiency_scale=FACTOR, active=nominal.version_id,
                  candidate=candidate.version_id, evaluator_boundary=boundary, cases=cases)
    (ROOT / 'reports/setup/twin_separation_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} separation checks across {len(cases)} matched simulator runs')


if __name__ == '__main__':
    public_worker() if sys.argv[1:] == ['--public-worker'] else main()
