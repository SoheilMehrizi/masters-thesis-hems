"""Check causal issuance, matched plant replay and isolated forecast errors."""
import hashlib
import json
from datetime import datetime, timezone

from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.forecast_error import CHANNELS, ForecastBias, OnlineForecast
from validate_healthy_reference import replay


def main():
    directory = ROOT / 'configs/simulation'
    path = directory / 'forecast_error_v1.json'
    healthy_path = directory / 'healthy_reference_v1.json'
    fixture = json.loads(path.read_text(encoding='utf-8'))
    healthy = json.loads(healthy_path.read_text(encoding='utf-8'))
    case, = [case for case in healthy['cases'] if case['id'] == fixture['reference_case']]
    config = configuration()
    start = case['start']
    horizon = fixture['horizon_steps']
    first = start + fixture['first_perturbed_issue_offset']
    end = start + fixture['end_perturbed_issue_offset_exclusive']

    def execute(bias=None):
        forecast = OnlineForecast(start, horizon, bias)
        issues, measurements = [], {}

        def receive(step, *values):
            measurements[step-1] = values
            issues.append(forecast.issue(step, *values))

        trace = replay(config, healthy, case, on_interval_start=receive)
        return trace, issues, measurements

    trace, reference, measurements = execute()
    assert len(reference) == healthy['transitions'] - 1
    for issue in reference:
        issued = issue['issue_step']
        for lead, row in enumerate(issue['rows'], start=1):
            assert row['target_step'] == issued + lead
            assert start <= row['source_step'] < issued < row['target_step']
            assert list(row['values'].values()) == list(measurements[row['source_step']])

    # Two input streams with identical available prefixes and different later
    # measurements must issue identical prefixes, including long-lead targets.
    alternate = OnlineForecast(start, horizon)
    changed_future = [alternate.issue(step, *(values if step < first else (50., 9., 6.)))
                      for step, values in ((t+1, v) for t, v in measurements.items())]
    assert changed_future[:first-start-1] == reference[:first-start-1]
    assert changed_future[first-start-1:] != reference[first-start-1:]
    results = []
    for variant in fixture['cases']:
        channel = variant['channel']
        bias = ForecastBias(channel, first, end, variant['scale'], variant['offset'])
        matched, issues, realized = execute(bias)
        assert matched == trace and realized == measurements
        changed = 0
        errors = []
        for base, perturbed in zip(reference, issues, strict=True):
            assert base['issue_step'] == perturbed['issue_step']
            active = first <= base['issue_step'] < end
            for old, new in zip(base['rows'], perturbed['rows'], strict=True):
                assert (new['target_step'], new['source_step']) == (old['target_step'], old['source_step'])
                expected = dict(old['values'])
                if active:
                    expected[channel] = expected[channel] * bias.scale + bias.offset
                assert new['values'] == expected
                changed += new['values'] != old['values']
                if active and new['target_step'] in realized:
                    actual = realized[new['target_step']][CHANNELS.index(channel)]
                    errors.append((abs(old['values'][channel]-actual), abs(new['values'][channel]-actual)))
        assert changed and errors
        count = len(errors)
        results.append(dict(case=variant, changed_predictions=changed, compared_to_realized=count,
                            baseline_mae=sum(a for a, _ in errors)/count,
                            perturbed_mae=sum(b for _, b in errors)/count,
                            plant_trace_exact=True, issues=issues))
        print(variant['id'], 'PASS', changed, flush=True)
    evidence = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), simulator=config,
                    fixture=fixture, healthy_fixture=healthy, future_suffix_test_passed=True,
                    input_hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (path, healthy_path)},
                    matched_plant_trace=trace, baseline_issues=reference, results=results)
    (ROOT / 'reports/setup/forecast_error_validation.json').write_text(
        json.dumps(evidence, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
