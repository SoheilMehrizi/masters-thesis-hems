"""Verify fixture role projection, measurement delay and future independence."""

import json

from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import ROOT


def main():
    report = json.loads((ROOT/'reports/setup/forecast_error_validation.json').read_text())
    trace = report['matched_plant_trace']
    names = trace['observation_names']
    start = trace['rows'][0]['step']
    values = {start: trace['initial_observation'][0]}
    values.update({row['step']+1: row['observation'][0] for row in trace['rows'][:-1]})
    forecasts = report['baseline_issues']
    step = start + 38
    policy = ViewPolicy(4, omitted=('electrical_storage_soc',),
                        delayed=('indoor_dry_bulb_temperature',), delay_steps=2)
    view = controller_view(step, names, values, forecasts, policy)
    clean = controller_view(step, names, {k: v for k, v in values.items() if k <= step},
                            [f for f in forecasts if f['issue_step'] <= step], policy)
    assert view == clean
    assert len(view['history']) == 4
    assert view['forecast']['issue_step'] == step
    for row in view['history']:
        assert 'electrical_storage_soc' not in row['fields']
        assert row['fields']['indoor_dry_bulb_temperature']['source_step'] == row['step']-2
    assert all(row['target_step'] > step for row in view['forecast']['rows'])
    assert not any(word in json.dumps(view) for word in ('predicted_', 'true_events', 'source_step": '+str(step+1)))

    delayed = 'indoor_dry_bulb_temperature'
    hidden = list(values[step])
    hidden[names.index(delayed)] = float('nan')
    assert controller_view(step, names, {**values, step: hidden}, forecasts, policy) == view
    sparse = controller_view(step, names, {step - 2: values[step - 2]}, [], policy)
    latest = sparse['history'][-1]
    assert latest == {'step': step, 'fields': {
        delayed: {'value': values[step - 2][names.index(delayed)], 'source_step': step - 2}}}
    output = ROOT/'reports/setup/controller_view_validation.json'
    output.write_text(json.dumps(dict(status='PASS', future_suffix_excluded=True, unreleased_value_ignored=True,
                                     delayed_arrival_without_current_row=True, view=view), indent=2), encoding='utf-8')
    print('PASS bounded, masked and delayed controller projection')


if __name__ == '__main__':
    main()
