"""Test hypothetical branch isolation and bounded prediction using CityLearn."""

import json
from dataclasses import asdict, replace
from math import isclose
from tempfile import TemporaryDirectory

from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import ROOT, configuration, make_environment
from hems_sim.simulation.forecast_error import OnlineForecast
from hems_sim.twins.operational import OperationalTwin, Parameters
from hems_sim.twins.reference import Evidence, INDOOR, ReferenceTwin
from hems_sim.twins.residuals import digest
from hems_sim.twins.rollout import HypotheticalPlan, PlanStep, rollout
from hems_sim.twins.synchronization import OUTDOOR, TwinSynchronizer


def rejects(call, expected):
    try:
        call()
    except ValueError as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f'Expected rejection: {expected}')


def scenario(store):
    config = dict(configuration(), simulation_start_time_step=0, simulation_end_time_step=24)
    environment = make_environment(config)
    try:
        reference, operational = ReferenceTwin(), OperationalTwin(store)
        origin = 17
        candidate = operational.create_candidate(Parameters(0.75, 0.8), evidence_ids=('synthetic-mismatch',),
                                                 decision_step=origin)
        sync = TwinSynchronizer(reference, operational, start_step=0, end_step=24, episode_id='rollout-witness')
        first, _ = environment.reset(seed=config['random_seed'])
        names, = environment.observation_names
        actions, = environment.action_names
        plant, = environment.buildings
        battery = plant.electrical_storage
        data = {0: first[0]}
        forecaster = OnlineForecast(0, 3)
        issues = []
        for local in range(origin):
            commands = [0.3 if name == 'electrical_storage' and local < 4 else 0.0 for name in actions]
            obs, _, done, truncated, _ = environment.step([commands])
            assert not done and not truncated
            data[local + 1] = obs[0]
            issues.append(forecaster.issue(local + 1, float(plant.weather.outdoor_dry_bulb_temperature[local]),
                                           -float(plant.solar_generation[local]),
                                           float(plant.energy_simulation.non_shiftable_load[local])))
        public = controller_view(origin, names, data, issues, ViewPolicy(14))
        frame = sync.sync(public, operational_version_id=candidate.version_id)
        original_snapshot = digest(frame)

        def plant_state():
            return environment.time_step, tuple(battery.soc), tuple(plant.energy_simulation.indoor_dry_bulb_temperature)

        def plan(transfers, features=()):
            return HypotheticalPlan(origin, 1, 'development-persistence-v1', 'synthetic intervention assumptions',
                                    tuple(PlanStep(origin + i, energy, features)
                                          for i, energy in enumerate(transfers)))

        before = plant_state()
        charge_plan = plan((0.4, 0.0, -0.4))
        charge = rollout(frame, charge_plan, reference, operational)
        from hems_sim.controllers.intervention import Outcome
        from hems_sim.controllers.twin_evaluation import TwinCandidate, evaluate_candidates, rank_supported

        alternatives = evaluate_candidates(
            frame, (TwinCandidate('storage', charge_plan, requires_battery=True),
                    TwinCandidate('thermal', charge_plan, requires_thermal=True)),
            (('nominal', operational.active_version.version_id), ('variant', candidate.version_id)),
            reference, operational, preference_version=1)
        assert alternatives[0].supported and not alternatives[1].supported
        assert alternatives[0].results[1][1] == charge
        # This fixture certifies support and the nominal reserve only. A
        # tariff-bearing comparison supplies a separate validated scorer.
        def reserve_score(branch):
            energy = branch.operational[-1].battery.energy_after_kwh
            return Outcome(0, 0, 0) if energy is not None and energy >= 1 else None

        ranking = rank_supported(alternatives, {'nominal': .5, 'variant': .5}, reserve_score, objective='robust')
        assert ranking == ('storage',)
        discharge = rollout(frame, plan((-0.4, 0.0, 0.4)), reference, operational)
        assert charge != discharge and charge.snapshot_sha256 == discharge.snapshot_sha256 == original_snapshot
        assert rollout(frame, charge_plan, reference, operational) == charge
        assert plant_state() == before and digest(frame) == original_snapshot
        assert all(row.thermal.status == 'missing_evidence' for row in charge.reference + charge.operational)
        assert charge.reference[0].battery.energy_after_kwh > charge.operational[0].battery.energy_after_kwh
        assert charge.reference[0].battery.energy_after_kwh > discharge.reference[0].battery.energy_after_kwh
        assert operational.active_version.version_id != candidate.version_id

        excessive = rollout(frame, plan((1.61, 0.0)), reference, operational)
        assert excessive.reference[0].battery.status == 'outside_nominal_limits'
        assert excessive.reference[1].battery.status == 'blocked_after_invalid_transfer'
        stale = replace(frame, battery=replace(frame.battery, measured_soc=replace(
            frame.battery.measured_soc, source_step=origin - 1)))
        assert rollout(stale, charge_plan, reference, operational).reference[0].battery.status == 'missing_initial_evidence'
        rejects(lambda: rollout(frame, replace(charge_plan, issued_step=origin + 1), reference, operational),
                'eligible issue time')
        rejects(lambda: rollout(frame, plan((0.0,) * 8), reference, operational), 'inside the episode')
        rejects(lambda: rollout(frame, plan((0.0,), ((INDOOR, 23.0),)), reference, operational),
                'thermal features')
        if frame.forecast:
            rejects(lambda: rollout(replace(frame, forecast=replace(frame.forecast, issue_step=origin + 1)),
                                    charge_plan, reference, operational), 'Forecast is unavailable')

        # Complete declared fixture values exercise multi-step thermal recursion.
        fixed = {'month_sin': 0.0, 'month_cos': 1.0, 'day_type_sin': 0.0, 'day_type_cos': 1.0,
                 'hour_sin': 0.0, 'hour_cos': 1.0, 'heating_demand': 2.0, 'cooling_demand': 0.0,
                 'direct_solar_irradiance': 0.0, 'diffuse_solar_irradiance': 0.0, 'occupant_count': 1.0}
        complete = [Evidence(channel, step, origin, value, 'synthetic complete history', 'declared')
                    for step in range(origin - reference.lookback, origin + 1)
                    for channel, value in dict(fixed, **{INDOOR: 22.0, OUTDOOR: 10.0}).items()]
        synthetic = replace(frame,
                            reference=reference.snapshot(origin, complete),
                            operational=operational.snapshot(origin, complete, version_id=candidate.version_id))
        initial = plan((0.0, 0.0, 0.0), tuple(fixed.items()))
        warmer = plan((0.0, 0.0, 0.0), tuple(dict(fixed, heating_demand=5.0).items()))
        thermal = rollout(synthetic, initial, reference, operational)
        branch = rollout(synthetic, warmer, reference, operational)
        assert all(row.thermal.status == 'predicted' for row in thermal.reference + thermal.operational)
        assert thermal.operational[0].thermal.temperature_c == thermal.reference[0].thermal.temperature_c + 0.75
        assert thermal.reference[-1].thermal.temperature_c != branch.reference[-1].thermal.temperature_c
        assert rollout(synthetic, initial, reference, operational) == thermal
        assert plant_state() == before

        # Explicit nominal plant witness. It runs only after isolation checks.
        actual = []
        for interval, prediction in zip(charge_plan.steps, charge.reference, strict=True):
            action = interval.battery_terminal_kwh / battery.nominal_power
            environment.step([[action if name == 'electrical_storage' else 0.0 for name in actions]])
            settled = float(battery.soc[interval.step]) * battery.capacity
            flow = float(battery.energy_balance[interval.step])
            assert isclose(flow, interval.battery_terminal_kwh, rel_tol=0, abs_tol=1e-6)
            assert isclose(settled, prediction.battery.energy_after_kwh, rel_tol=0, abs_tol=2e-6)
            actual.append(dict(step=interval.step, settled_kwh=settled,
                               nominal_rollout_kwh=prediction.battery.energy_after_kwh))
        return dict(charge=asdict(charge), discharge=asdict(discharge), actual_battery=actual,
                    thermal_fixture=asdict(thermal), alternate_thermal_fixture=asdict(branch))
    finally:
        environment.close()


def main():
    output = ROOT / 'outputs'
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as directory:
        evidence = scenario(directory)
    checks = ['same starting snapshot', 'fork order independence', 'plant immutability', 'nominal storage parity',
              'candidate independence and active stability', 'invalid transfer and stale state',
              'bounded episode horizon', 'issue-time and observed-channel checks', 'thermal missing evidence',
              'complete synthetic thermal recursion']
    report = dict(status='PASS', checks=checks, **evidence)
    (ROOT / 'reports/setup/twin_rollout_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} isolated rollout checks')


if __name__ == '__main__':
    main()
