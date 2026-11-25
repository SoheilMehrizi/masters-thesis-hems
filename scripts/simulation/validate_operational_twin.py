"""Validate candidate lineage, evaluation isolation and battery conversion."""

import json
from dataclasses import asdict
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from hems_sim.simulation.environment import ROOT, configuration, make_environment
from hems_sim.twins.operational import OperationalTwin, Parameters
from hems_sim.twins.reference import ReferenceTwin
from validate_reference_twin import reset_witness


def rejects(action, expected):
    try:
        action()
    except ValueError as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f'Expected rejection: {expected}')


def battery_witness(config, twin, candidate):
    env = make_environment(dict(config, simulation_start_time_step=0, simulation_end_time_step=4))
    try:
        env.reset(seed=config['random_seed'])
        building, = env.buildings
        names, = env.action_names
        battery = building.electrical_storage
        rows = []
        for step, command in enumerate((0.5, 0.5, -0.5, -0.25)):
            opening = float(battery.energy_init)
            env.step([[command if name == 'electrical_storage' else 0.0 for name in names]])
            flow = float(battery.energy_balance[step])
            actual = float(battery.soc[step]) * battery.capacity
            nominal = twin.predict_battery(opening, flow, decision_step=step)
            adjusted = twin.predict_battery(opening, flow, decision_step=step, version_id=candidate.version_id)
            assert nominal.status == adjusted.status == 'predicted'
            assert isclose(nominal.energy_after_kwh, actual, rel_tol=0, abs_tol=1e-6)
            assert isclose(adjusted.transfer_efficiency, 0.8 * nominal.transfer_efficiency)
            assert adjusted.energy_after_kwh < nominal.energy_after_kwh
            rows.append(dict(step=step, opening_kwh=opening, transfer_kwh=flow, measured_after_kwh=actual,
                             nominal=asdict(nominal), candidate=asdict(adjusted)))
        assert {row['transfer_kwh'] > 0 for row in rows} == {True, False}
        return rows
    finally:
        env.close()


def main():
    config = configuration()
    frozen = ReferenceTwin()
    data, _ = reset_witness(config, frozen, 0, 0.6)
    decision_step = frozen.lookback
    reference_state = frozen.snapshot(decision_step, data)
    frozen_before = frozen.predict_temperature(reference_state)
    output_root = ROOT / 'outputs'
    output_root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output_root) as directory:
        twin = OperationalTwin(directory)
        nominal = twin.active_version
        thermal = twin.create_candidate(Parameters(thermal_offset_c=0.75),
                                        evidence_ids=('synthetic-thermal-offset',), decision_step=decision_step)
        battery = twin.create_candidate(Parameters(battery_transfer_efficiency_scale=0.8),
                                         evidence_ids=('synthetic-battery-scale',), decision_step=0)
        descendant = twin.create_candidate(Parameters(0.75, 0.8), evidence_ids=('synthetic-combination',),
                                            decision_step=decision_step, parent_id=thermal.version_id)
        assert descendant.parent_id == thermal.version_id
        assert twin.create_candidate(thermal.parameters, evidence_ids=thermal.evidence_ids,
                                     decision_step=decision_step) == thermal
        rejects(lambda: twin.create_candidate(Parameters(), evidence_ids=(), decision_step=0), 'provenance')
        rejects(lambda: twin.create_candidate(Parameters(), evidence_ids=('early',),
                                               decision_step=decision_step - 1, parent_id=thermal.version_id), 'predate')

        nominal_state = twin.snapshot(decision_step, data)
        candidate_state = twin.snapshot(decision_step, data, version_id=thermal.version_id)
        candidate_after = twin.predict_temperature(candidate_state, version_id=thermal.version_id)
        active = twin.predict_temperature(nominal_state)
        assert active.temperature_c == frozen_before.temperature_c
        assert candidate_after.temperature_c == active.temperature_c + 0.75
        sparse = twin.snapshot(decision_step, (), version_id=thermal.version_id)
        assert twin.predict_temperature(sparse, version_id=thermal.version_id).status == 'missing_evidence'
        rejects(lambda: twin.snapshot(decision_step - 1, data, version_id=thermal.version_id), 'unavailable')
        rejects(lambda: twin.predict_temperature(candidate_state), 'snapshot/version mismatch')
        rejects(lambda: twin.version('../invalid'), 'version ID')

        rows = battery_witness(config, twin, battery)
        assert twin.predict_battery(0., -1., decision_step=0).status == 'outside_nominal_limits'
        assert twin.predict_battery(3., 2., decision_step=0).status == 'outside_nominal_limits'
        assert twin.active_version == nominal and twin.predict_temperature(nominal_state) == active
        assert frozen.predict_temperature(reference_state) == frozen_before
        reopened = OperationalTwin(directory)
        assert reopened.active_version == nominal
        assert all(reopened.version(record.version_id) == record for record in (thermal, battery, descendant))
        assert reopened.predict_temperature(candidate_state, version_id=thermal.version_id) == candidate_after

        path = Path(directory) / f'{thermal.version_id}.json'
        path.write_bytes(path.read_bytes() + b' ')
        rejects(lambda: reopened.version(thermal.version_id), 'digest mismatch')
        assert reopened.predict_temperature(nominal_state) == active

    report = dict(status='PASS', active_version=nominal.version_id, reference_model_id=frozen.model_id,
                  versions=[dict(version_id=record.version_id, **asdict(record))
                            for record in (nominal, thermal, battery, descendant)],
                  thermal=dict(reference_c=frozen_before.temperature_c, operational_c=active.temperature_c,
                               candidate_c=candidate_after.temperature_c),
                  battery=rows, checked=['content-addressed version persistence', 'lineage and availability',
                                         'idempotent creation', 'digest mismatch rejection', 'snapshot pinning',
                                         'thermal offset isolation', 'missing evidence propagation',
                                         'reference/active stability', 'nominal battery transfer parity',
                                         'candidate charge/discharge efficiency', 'nominal limits'])
    (ROOT / 'reports/setup/operational_twin_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"PASS {len(report['checked'])} checks and {len(rows)} battery conversion witnesses")


if __name__ == '__main__':
    main()
