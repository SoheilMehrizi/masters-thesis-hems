"""Fit one weather-residual likelihood on fit rows and audit it on calibration rows."""

import hashlib
import json
from dataclasses import asdict
from math import isclose, log
from statistics import mean, median

from hems_sim.diagnosis.joint_filter import EvidenceStamp, JointFilter, JointState, Likelihood, StateSpace
from hems_sim.diagnosis.forecast_consistency import FIXTURE_RULE, check_outdoor_forecast
from hems_sim.diagnosis.likelihoods import relative_weights, smoothed_prior, student_t_log_density
from hems_sim.simulation.benchmark_sampling import split_access, split_roster
from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.simulation.environment import ROOT, configuration
from hems_sim.simulation.forecast_error import ForecastBias, OnlineForecast
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.residuals import capture_predictions, measure_residual
from hems_sim.twins.synchronization import OUTDOOR, TwinSynchronizer
from validate_healthy_reference import replay


CHANNEL = 'outdoor_temperature_c'
DEGREES = 4
SCALE_FLOOR_C = 0.5
PRIOR_STRENGTH = 2.0
PRIORS = (0.1, 0.5, 0.9)


def collect(config, manifest, roster, healthy, fixture, role, reference, operational):
    group, = [item for item in manifest['groups'] if item['split'] == role]
    start = group['start']
    steps, seed = manifest['transitions'], healthy['seed']
    assignment = f"{group['id']}:{seed}:{manifest['paraphrase_slots'][0]}"
    for step in range(start, start + steps + 1):
        split_access(roster, role, assignment, step)
    first = start + fixture['first_perturbed_issue_offset']
    after = start + fixture['end_perturbed_issue_offset_exclusive']
    bias, = [row for row in fixture['cases'] if row['channel'] == CHANNEL]
    forecasters = (OnlineForecast(start, 1), OnlineForecast(
        start, 1, ForecastBias(CHANNEL, first, after, bias['scale'], bias['offset'])))
    issues = [[], []]

    def deliver(step, *values):
        for engine, stream in zip(forecasters, issues, strict=True):
            stream.append(engine.issue(step, *values))

    trace = replay(config, healthy, {'start': start, 'hvac': 0.2}, on_interval_start=deliver)
    observations = {start: trace['initial_observation'][0]}
    observations.update({row['step'] + 1: row['observation'][0] for row in trace['rows'][:-1]})
    dataset = []
    for changed, stream in enumerate(issues):
        episode = f"{group['id']}-pair-{changed}"
        sync = TwinSynchronizer(reference, operational, start_step=start, end_step=start + steps,
                                history_steps=24, episode_id=episode)
        for issue in range(first, after):
            target = issue + 1
            frame = sync.sync(controller_view(issue, trace['observation_names'], observations, stream, ViewPolicy(24)))
            consistency = check_outdoor_forecast(frame, target, declared_rule=FIXTURE_RULE)
            assert check_outdoor_forecast(frame, target, declared_rule='undeclared').status == 'unsupported_rule'
            masked = TwinSynchronizer(reference, operational, start_step=start, end_step=start + steps,
                                      history_steps=24, episode_id=episode)
            masked_frame = masked.sync(controller_view(issue, trace['observation_names'], observations, stream,
                                                       ViewPolicy(24, omitted=(OUTDOOR,))))
            assert check_outdoor_forecast(masked_frame, target, declared_rule=FIXTURE_RULE).status == 'missing_public_source'
            prediction, = [record for record in capture_predictions(
                frame, reference, operational, forecast_version='pilot-issued-temperature-v1')
                           if record.quantity == CHANNEL and record.target_step == target]
            settled = sync.sync(controller_view(target, trace['observation_names'], observations, stream, ViewPolicy(14)))
            residual = measure_residual(prediction, settled)
            assert residual.status == 'computed' and residual.observation.available_at == target
            dataset.append(dict(issue=issue, target=target, synthetic_label=changed,
                                evidence_id=residual.evidence_id, available_at=settled.decision_step,
                                error_c=residual.observed_minus_predicted, issue_consistency=asdict(consistency)))
    count = after - first
    assert all(a['target'] == b['target'] and isclose(a['error_c'] - b['error_c'], bias['offset'])
               for a, b in zip(dataset[:count], dataset[count:], strict=True))
    return group['id'], dataset


def fit_density(rows):
    values = [[row['error_c'] for row in rows if row['synthetic_label'] == label] for label in (0, 1)]
    locations = tuple(median(record) for record in values)
    centered = [abs(value - location) for group, location in zip(values, locations, strict=True) for value in group]
    scale = max(SCALE_FLOOR_C, 1.4826 * median(centered))
    return locations, scale


def assess(filter_, rows, locations, scale, base):
    # Two paired training conditions are weighted equally by physical group.
    # For this two-regime pilot, vary the base distribution to inspect sensitivity.
    prior = (1.0 - base, base)
    observations = []
    for row in rows:
        scores = tuple(student_t_log_density(row['error_c'], location=location, scale=scale, degrees=DEGREES)
                       for location in locations)
        step = row['available_at']
        belief = filter_.initialize(step, prior)
        likelihood = Likelihood(filter_.space.space_id, step, 'pilot-t4-weather-v1',
                                (EvidenceStamp(row['evidence_id'], step),), log_weights=scores)
        posterior = filter_.condition(belief, likelihood).posterior.probabilities
        observations.append(dict(**row, posterior_bias=posterior[1],
                                 negative_log_score=-log(posterior[row['synthetic_label']])))
    return dict(prior_bias=base, prior_only_brier=mean((base - r['synthetic_label'])**2 for r in rows),
                brier=mean((r['posterior_bias'] - r['synthetic_label'])**2 for r in observations),
                mean_log_loss=mean(r['negative_log_score'] for r in observations), observations=observations)


def main():
    directory = ROOT / 'configs/simulation'
    paths = [directory / name for name in ('benchmark_split_candidate_v1.json', 'healthy_reference_v1.json',
                                           'forecast_error_v1.json')]
    manifest, healthy, fixture = [json.loads(path.read_bytes()) for path in paths]
    roster = split_roster(manifest)
    config = configuration()
    reference, operational = ReferenceTwin(), OperationalTwin()
    fit_group, fit_rows = collect(config, manifest, roster, healthy, fixture, 'fit', reference, operational)
    locations, scale = fit_density(fit_rows)
    calibration_group, check_rows = collect(config, manifest, roster, healthy, fixture, 'calibration',
                                            reference, operational)
    assert not {row['target'] for row in fit_rows} & {row['target'] for row in check_rows}
    for row in fit_rows + check_rows:
        result = row['issue_consistency']
        assert result['status'] == ('inconsistent' if row['synthetic_label'] else 'consistent')
        assert isclose(result['offset_c'], 2 * row['synthetic_label'], abs_tol=1e-6)
        assert result['source_step'] <= result['available_at'] <= row['issue'] < row['target']
    issue_check = {
        name: dict(rows=len(rows), consistent=sum(row['issue_consistency']['status'] == 'consistent' for row in rows),
                   inconsistent=sum(row['issue_consistency']['status'] == 'inconsistent' for row in rows))
        for name, rows in (('fit', fit_rows), ('calibration', check_rows))
    }
    assert smoothed_prior((1, 1), (.5, .5), PRIOR_STRENGTH) == (.5, .5)
    assert smoothed_prior((1, 3), (.5, .5), PRIOR_STRENGTH) == (1 / 3, 2 / 3)
    assert relative_weights((None, 0.0)) == (0.0, 1.0)
    graph = (directory / 'causal_graph_structure_v1.json').read_bytes()
    graph_id = json.loads(graph)['version'] + ':' + hashlib.sha256(graph).hexdigest()
    filter_ = JointFilter(StateSpace(graph_id, (JointState('nominal_forecast'),
                                               JointState('warmer_forecast', ('outdoor_forecast_bias',)))))
    result = dict(status='PASS', scope='one-step, two-regime developmental weather likelihood',
                  seed=healthy['seed'], citylearn_commit=config['expected_commit'], graph_id=graph_id,
                  input_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
                  degrees=DEGREES, scale_floor_c=SCALE_FLOOR_C, fitted_scale_c=scale, fitted_locations_c=locations,
                  fit_group=fit_group, fit_rows=fit_rows, calibration_group=calibration_group,
                  calibration_target_count=len({row['target'] for row in check_rows}),
                  issue_consistency_rule=FIXTURE_RULE, issue_consistency=issue_check,
                  sensitivity=[assess(filter_, check_rows, locations, scale, prior) for prior in PRIORS])
    (ROOT / 'reports/setup/scm_likelihood_pilot.json').write_text(
        json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print('PASS disjoint one-step likelihood pilot', locations, scale,
          [(row['prior_bias'], row['brier']) for row in result['sensitivity']], flush=True)
    print('PASS issue-time forecast consistency', issue_check, flush=True)


if __name__ == '__main__':
    main()
