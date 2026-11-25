"""Validate both model snapshots against timestamped public benchmark views."""

import json
from copy import deepcopy
from dataclasses import asdict

from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import ROOT
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import INDOOR, ReferenceTwin
from hems_sim.twins.synchronization import BATTERY_SOC, CONNECTED, OUTDOOR, TwinSynchronizer


def rejects(call, expected):
    try:
        call()
    except ValueError as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f'Expected rejection: {expected}')


def main():
    report = json.loads((ROOT / 'reports/setup/forecast_error_validation.json').read_bytes())
    trace = report['matched_plant_trace']
    names = trace['observation_names']
    start = trace['rows'][0]['step']
    end = trace['rows'][-1]['step'] + 1
    observations = {start: trace['initial_observation'][0]}
    observations.update({row['step'] + 1: row['observation'][0] for row in trace['rows'][:-1]})
    forecasts = report['baseline_issues']
    reference, operational = ReferenceTwin(), OperationalTwin()

    def create():
        return TwinSynchronizer(reference, operational, start_step=start, end_step=end)

    def view(step, policy=ViewPolicy(14), source=observations, issued=forecasts):
        return controller_view(step, names, source, issued, policy)

    sync = create()
    earliest = sync.sync(view(start))
    assert earliest.battery.settled_step is None and earliest.ev is not None
    capacity = reference.nominal_parameters()['stationary_battery']['capacity']
    assert earliest.battery.nominal_capacity_kwh == capacity
    disconnect = start + 12
    disconnected = sync.sync(view(disconnect))
    connection, = [item for item in disconnected.latest if item.channel == CONNECTED]
    assert connection.value == 0 and disconnected.ev is None
    before, after = [sync.sync(view(start + offset)) for offset in (13, 14)]
    row_before = [item for item in before.reference.evidence if item.channel == INDOOR and item.step == start + 13]
    row_after = [item for item in after.reference.evidence if item.channel == INDOOR and item.step == start + 13]
    assert len(row_before) == len(row_after) == 1
    assert row_before[0].available_at == start + 13 and row_after[0].available_at == start + 14
    assert row_after[0].value == observations[start + 14][names.index(INDOOR)]
    assert after.battery.settled_step == start + 13
    assert after.battery.energy_kwh == after.battery.measured_soc.value * capacity

    step = start + 38
    policy = ViewPolicy(14, omitted=(BATTERY_SOC,), delayed=(INDOOR,), delay_steps=2)
    bounded = view(step, policy)
    frame = create().sync(bounded)
    clipped = create().sync(view(step, policy, {key: value for key, value in observations.items() if key <= step},
                                  [entry for entry in forecasts if entry['issue_step'] <= step]))
    assert clipped == frame
    assert frame.battery is None and frame.forecast.issue_step == step
    assert len({row.available_at for row in frame.history}) == 14
    indoor, = [item for item in frame.latest if item.channel == INDOOR]
    assert (indoor.source_step, indoor.available_at) == (step - 2, step)
    assert max(item.step for item in frame.reference.evidence if item.channel == INDOOR) == step - 3
    assert all(item.step <= step and item.available_at <= step for item in frame.reference.evidence)
    assert {item.channel for item in frame.reference.evidence} == {INDOOR, OUTDOOR, 'hour_sin', 'hour_cos'}
    prediction = reference.predict_temperature(frame.reference)
    paired = operational.predict_temperature(frame.operational)
    assert frame.reference == frame.operational.thermal
    assert prediction.status == paired.status == 'missing_evidence'
    assert prediction.missing == paired.missing

    stream = create()
    for at in range(step - 13, step + 1):
        streamed = stream.sync(view(at, ViewPolicy(1, policy.omitted, policy.delayed, policy.delay_steps)))
    assert streamed == frame and stream.sync(bounded) == frame
    rejected = deepcopy(bounded)
    rejected['history'][-1]['fields']['true_events'] = {'source_step': step, 'value': 1}
    rejects(lambda: stream.sync(rejected), 'Unsupported Twin measurement')
    rejected = deepcopy(bounded)
    rejected['history'][-1]['fields'][INDOOR]['source_step'] = step + 1
    rejects(lambda: stream.sync(rejected), 'timestamp')
    rejected = deepcopy(bounded)
    rejected['forecast']['issue_step'] = step + 1
    rejects(lambda: stream.sync(rejected), 'Forecast unavailable')
    rejected = deepcopy(bounded)
    rejected['forecast']['rows'][0]['values']['pv_kwh'] += 1.0
    rejects(lambda: stream.sync(rejected), 'Conflicting values')
    rejects(lambda: stream.sync(view(step - 1)), 'earlier')
    assert stream.sync(bounded) == frame
    assert reference.model_id == earliest.reference.model_id
    assert operational.active_version.version_id == earliest.operational.version_id
    healthy = json.loads((ROOT / 'reports/setup/healthy_reference_validation.json').read_bytes())
    summer, = [entry['trace'] for entry in healthy['results'] if entry['case']['id'] == 'healthy-summer']
    origin = summer['rows'][0]['step']
    summer_obs = {origin: summer['initial_observation'][0]}
    summer_obs.update({row['step'] + 1: row['observation'][0] for row in summer['rows'][:-1]})
    summer_sync = TwinSynchronizer(reference, operational, start_step=origin, end_step=origin + 72)
    summer_first = summer_sync.sync(controller_view(origin, summer['observation_names'], summer_obs, (), ViewPolicy(14)))
    assert summer_first.battery.settled_step is None
    summer_next = summer_sync.sync(controller_view(origin + 14, summer['observation_names'], summer_obs, (),
                                                    ViewPolicy(14)))
    summer_indoor, = [item for item in summer_next.reference.evidence
                      if item.channel == INDOOR and item.step == origin + 13]
    assert summer_indoor.available_at == origin + 14

    evidence = dict(status='PASS', interval=dict(start=start, end=end), cutoff=step, history_budget=14,
                    checks=['reset state', 'disconnected EV state', 'lagged LSTM temperature at warm-up boundary',
                            'nominal battery energy estimate', 'identical Twin inputs', 'delay and masking',
                            'future suffix independence', 'single-step and batched synchronization parity',
                            'boundary and channel rejection', 'immutable issued forecasts', 'atomic rejection',
                            'thermal abstention and version stability', 'nonzero episode start'],
                    warmup=dict(pre=asdict(row_before[0]), post=asdict(row_after[0])),
                    synchronized=asdict(frame), reference_prediction=asdict(prediction),
                    operational_prediction=asdict(paired))
    (ROOT / 'reports/setup/twin_synchronization_validation.json').write_text(
        json.dumps(evidence, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f"PASS {len(evidence['checks'])} Twin synchronization checks")


if __name__ == '__main__':
    main()
