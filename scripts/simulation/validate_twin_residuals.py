"""Exercise forecast and Twin evidence against real controller-projected traces."""

import json
from dataclasses import asdict, replace
from math import isclose

from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import ROOT
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import INDOOR, ReferenceTwin
from hems_sim.twins.residuals import capture_predictions, measure_residual
from hems_sim.twins.synchronization import OUTDOOR, TwinSynchronizer


def main():
    fixture = json.loads((ROOT / 'reports/setup/forecast_error_validation.json').read_bytes())
    trace = fixture['matched_plant_trace']
    start = trace['rows'][0]['step']
    end = trace['rows'][-1]['step'] + 1
    names = trace['observation_names']
    measurements = {start: trace['initial_observation'][0]}
    measurements.update({row['step'] + 1: row['observation'][0] for row in trace['rows'][:-1]})
    nominal = fixture['baseline_issues']
    bias_record, = [item for item in fixture['results'] if item['case']['id'] == 'temperature-warm-bias']
    warm = bias_record['issues']
    reference, operational = ReferenceTwin(), OperationalTwin()

    def synchronize(step, issued=nominal, *, policy=ViewPolicy(14), identity='residual-witness', source=measurements):
        view = controller_view(step, names, source, issued, policy)
        sync = TwinSynchronizer(reference, operational, start_step=start, end_step=end, episode_id=identity)
        return sync.sync(view)

    step = start + 38
    initial = synchronize(step)
    normal = capture_predictions(initial, reference, operational, forecast_version='persistence-v1')
    biased = capture_predictions(synchronize(step, warm), reference, operational, forecast_version='warm-bias-v1')
    clipped = synchronize(step, [issue for issue in nominal if issue['issue_step'] <= step],
                          source={k: v for k, v in measurements.items() if k <= step})
    assert normal == capture_predictions(clipped, reference, operational, forecast_version='persistence-v1')
    target = step + 1

    def select(records, producer, quantity):
        record, = [item for item in records if item.producer == producer and item.quantity == quantity
                   and item.target_step == (step if producer.endswith('_twin') else target)]
        return record

    weather = select(normal, 'issued_forecast', 'outdoor_temperature_c')
    warmer = select(biased, 'issued_forecast', 'outdoor_temperature_c')
    pv = select(normal, 'issued_forecast', 'pv_kwh')
    frozen = select(normal, 'reference_twin', 'indoor_temperature_c')
    active = select(normal, 'operational_twin', 'indoor_temperature_c')
    assert frozen.status == active.status == 'missing_evidence' and frozen.missing_inputs == active.missing_inputs
    assert frozen.producer_version != active.producer_version and frozen.evidence_id != active.evidence_id
    assert measure_residual(frozen, initial).status == 'prediction_unavailable'
    assert measure_residual(pv, initial).status == 'observation_unsupported'
    assert measure_residual(weather, initial).status == 'pending_observation'
    settled = synchronize(target)
    residual = measure_residual(weather, settled)
    shifted = measure_residual(warmer, settled)
    assert residual.status == shifted.status == 'computed'
    expected = measurements[target][names.index(OUTDOOR)]
    assert residual.observation.value == shifted.observation.value == expected
    assert residual.observed_minus_predicted == expected - weather.value
    assert isclose(residual.observed_minus_predicted - shifted.observed_minus_predicted, warmer.value - weather.value)
    assert residual.prediction_id == weather.evidence_id and residual.evidence_id != shifted.evidence_id

    delayed = ViewPolicy(14, delayed=(OUTDOOR,), delay_steps=2)
    absent = measure_residual(weather, synchronize(target, policy=delayed))
    late = measure_residual(weather, synchronize(target + 2, policy=delayed))
    assert absent.status == 'missing_observation' and absent.observed_minus_predicted is None
    assert late.observation.source_step == target and late.observation.available_at == target + 2
    assert late.observed_minus_predicted == residual.observed_minus_predicted

    # Synthetic positive thermal witness exercises alignment even though the
    # actual runtime Twin abstains on these controller inputs.
    indoor = replace(frozen, producer='synthetic_timing_fixture', status='predicted', value=20.0, missing_inputs=())
    assert measure_residual(indoor, initial).status == 'pending_observation'
    controlled = measure_residual(indoor, settled)
    assert controlled.observation.source_step == target
    assert controlled.observed_minus_predicted == measurements[target][names.index(INDOOR)] - 20.0
    try:
        measure_residual(weather, synchronize(target, identity='different-episode'))
    except ValueError as error:
        assert 'same episode' in str(error)
    else:
        raise AssertionError('Cross-episode measurement accepted')

    def record(item):
        return dict(evidence_id=item.evidence_id, **asdict(item))

    output = dict(status='PASS', checks=[
        'stable forecast and input provenance', 'future suffix independence', 'separate Twin version IDs',
        'Twin abstention and unsupported channels', 'pending and delayed observation', 'signed weather residual',
        'forecast bias isolation on matched plant', 'indoor completed-interval alignment', 'cross-episode rejection',
    ], prediction_records=[record(item) for item in (weather, warmer, pv, frozen, active, indoor)],
        residual_records=[record(item) for item in (residual, shifted, absent, late, controlled)])
    (ROOT / 'reports/setup/twin_residual_validation.json').write_text(
        json.dumps(output, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"PASS {len(output['checks'])} evidence and residual checks")


if __name__ == '__main__':
    main()
