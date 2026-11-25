"""Validate P5.5 dependence, evidence provenance and supported update paths."""

import hashlib
import json
from dataclasses import replace
from math import isclose, log, prod

from hems_sim.diagnosis.dependent_inference import (
    ContextModel, DependentInference, EvidenceItem, JointEvidence, JointParameters, observation_source_id,
)
from hems_sim.diagnosis.joint_filter import EvidenceStamp, JointState, StateSpace
from hems_sim.paths import ROOT
from hems_sim.simulation.controller_view import ViewPolicy, controller_view
from hems_sim.twins.operational import OperationalTwin
from hems_sim.twins.reference import ReferenceTwin
from hems_sim.twins.residuals import capture_predictions, measure_residual
from hems_sim.twins.synchronization import TwinSynchronizer
from validate_joint_filter import rejects, same


def public_weather_residual():
    fixture = json.loads((ROOT / 'reports/setup/forecast_error_validation.json').read_bytes())
    trace = fixture['matched_plant_trace']
    start, end = trace['rows'][0]['step'], trace['rows'][-1]['step'] + 1
    observations = {start: trace['initial_observation'][0]}
    observations.update({row['step'] + 1: row['observation'][0] for row in trace['rows'][:-1]})
    reference, operational = ReferenceTwin(), OperationalTwin()
    sync = TwinSynchronizer(reference, operational, start_step=start, end_step=end, episode_id='weather-witness')

    def frame(step):
        view = controller_view(step, trace['observation_names'], observations, fixture['baseline_issues'], ViewPolicy(14))
        return sync.sync(view)

    step = start + 38
    prediction, = (record for record in capture_predictions(frame(step), reference, operational,
                                                           forecast_version='persistence-v1')
                   if record.quantity == 'outdoor_temperature_c' and record.target_step == step + 1)
    pending = measure_residual(prediction, frame(step))
    rejects(lambda: EvidenceItem.from_residual(pending), 'computed residual')
    return measure_residual(prediction, frame(step + 1))


def main():
    graph = (ROOT / 'configs/simulation/causal_graph_structure_v1.json').read_bytes()
    graph_id = json.loads(graph)['version'] + ':' + hashlib.sha256(graph).hexdigest()
    a, b = 'battery_efficiency_loss', 'operational_efficiency_mismatch'
    space = StateSpace(graph_id, (
        JointState('healthy'), JointState('battery-only', (a,)), JointState('model-only', (b,)),
        JointState('both', (a, b)), JointState('other', unmodeled=True),
    ))
    identity = tuple(((index, 1.0),) for index in range(len(space.states)))
    coupled = (((0, .8), (3, .2)), ((1, .5), (3, .5)), *identity[2:])
    version = 'synthetic-ambiguous-signature-v1'
    parameters = JointParameters('synthetic-dependent-v1', space, (.5, .2, .1, .1, .1),
                                 (ContextModel('dispatch', coupled),
                                  ContextModel('hold', identity, (version,))))
    inference = DependentInference(parameters)
    start = inference.initialize(episode_id='synthetic', start_step=10, context_id='dispatch')
    predicted = inference.advance(start, next_context_id='hold')
    predicted_hold = inference.advance(inference.initialize(episode_id='synthetic', start_step=10, context_id='hold'),
                                       next_context_id='hold')
    same(predicted.belief.probabilities, (.4, .1, .1, .3, .1))
    same(predicted_hold.belief.probabilities, parameters.prior)
    assert dict(coupled[1])[3] > dict(coupled[0])[3]  # B at the next step given A-only vs healthy.
    assert predicted.belief.last_kernel_id != predicted_hold.belief.last_kernel_id
    rejects(lambda: inference.advance(start, next_context_id='undeclared'), 'No model')
    rejects(lambda: replace(parameters, prior=list(parameters.prior)), 'immutable tuples')
    rejects(lambda: ContextModel('mutable', (list(coupled[0]), *coupled[1:])), 'immutable tuples')
    checks = ['source-context joint transition and immutable versioned parameters']

    empty = inference.condition(predicted)
    assert empty.status == 'prior_only' and empty.state == predicted
    items = (EvidenceItem('synthetic', EvidenceStamp('signature', 11), ('reading-11',)),
             EvidenceItem('synthetic', EvidenceStamp('raw', 11), ('reading-11',)))
    block = JointEvidence('synthetic', inference.parameter_id, 'hold', 11, version, items, (1, .2, .2, 1, .5))
    unsupported = inference.condition(predicted, replace(block, version='pilot-t4-weather-v1', weights=()))
    assert unsupported.status == 'evidence_unsupported' and unsupported.state == predicted
    impossible = inference.condition(predicted, replace(block, weights=(0,) * 5))
    assert impossible.status == 'inconsistent_evidence' and impossible.state == predicted
    checks.append('prior-only, unsupported and inconsistent evidence leave prediction intact')

    result = inference.condition(predicted, block)
    assert result.status == 'conditioned' and result.evaluated_block_id
    assert result.state.assimilated_sources == ('reading-11',)
    summary = inference.probabilities(result.state)
    same(tuple(summary['states'].values()), tuple(weight / .79 for weight in (.4, .02, .02, .3, .05)))
    assert isclose(summary['unmodeled'], .05 / .79)
    assert isclose(summary['states']['healthy'] / summary['states']['both'], .4 / .3)
    joint = inference.probability(result.state, all_causes=(a, b))
    marginal_product = prod(summary['causes'].values())
    assert isclose(joint, summary['states']['both']) and joint > marginal_product
    checks.append('ambiguous evidence preserves joint-to-healthy odds and unmodeled mass')

    rejects(lambda: inference.condition(result.state, block), 'unassimilated')
    next_state = inference.advance(result.state, next_context_id='hold')
    renamed = EvidenceItem('synthetic', EvidenceStamp('derived-again', 12), ('reading-11',))
    rejects(lambda: inference.condition(next_state, replace(block, decision_step=12, items=(renamed,))),
            'assimilated evidence sources')
    fresh = replace(renamed, source_ids=('reading-12',))
    updated_again = inference.condition(next_state, replace(block, decision_step=12, items=(fresh,),
                                                            weights=(), log_weights=(0, 0, 0, log(2), 0)))
    same(updated_again.state.belief.probabilities,
         tuple(weight / 1.09 for weight in (.4, .02, .02, .6, .05)))
    assert updated_again.state.assimilated_sources == ('reading-11', 'reading-12')
    for item in (replace(items[0], episode_id='other-episode'),
                 replace(items[0], stamp=EvidenceStamp('future', 12)),
                 replace(items[0], stamp=EvidenceStamp('before-episode', 9))):
        rejects(lambda: inference.condition(predicted, replace(block, items=(item,))), 'available within')
    for changed in (replace(block, decision_step=10), replace(block, context_id='dispatch'),
                    replace(block, parameter_id='wrong-model'), replace(block, episode_id='other-episode')):
        rejects(lambda: inference.condition(predicted, changed), 'different episode')
    other = DependentInference(replace(parameters, version='other-version'))
    rejects(lambda: other.advance(result.state, next_context_id='hold'), 'different parameter set')
    checks.append('replay rejection and successful assimilation of fresh evidence at the next cutoff')

    residual = public_weather_residual()
    item = EvidenceItem.from_residual(residual)
    assert item.stamp.available_at == residual.evaluated_step
    assert item.source_ids == (observation_source_id(residual.observation),)
    assert item.source_ids == (observation_source_id(replace(
        residual.observation, available_at=residual.observation.available_at + 1)),)
    rejects(lambda: EvidenceItem.from_residual(replace(
        residual, observation=replace(residual.observation, source='evaluator'))), 'public observation')
    weather = inference.initialize(episode_id=item.episode_id, start_step=residual.evaluated_step, context_id='hold')
    weather_block = JointEvidence(item.episode_id, inference.parameter_id, 'hold', weather.belief.step,
                                  'pilot-t4-weather-v1', (item,), ())
    early_observation = replace(item, observation_step=weather.episode_start - 1)
    rejects(lambda: inference.condition(weather, replace(weather_block, items=(early_observation,))),
            'available within')
    result_weather = inference.condition(weather, weather_block)
    assert result_weather.status == 'evidence_unsupported' and result_weather.state == weather
    checks.append('eligible P4.4 weather lineage is retained without enabling the weather pilot')

    report = dict(status='PASS', scope='synthetic belief parameters and public P4.4 provenance fixture',
                  graph_id=graph_id, parameter_id=inference.parameter_id, checks=checks,
                  prior=parameters.prior, predicted=inference.probabilities(predicted), posterior=summary,
                  joint_probability=joint, product_of_marginals=marginal_product,
                  evaluated_block_id=result.evaluated_block_id, kernel_id=predicted.belief.last_kernel_id,
                  likelihood_id=result.state.belief.last_likelihood_id, weather_evidence_id=item.stamp.evidence_id,
                  weather_source_ids=item.source_ids, weather_status=result_weather.status)
    (ROOT / 'reports/setup/dependent_inference_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} dependent-inference check groups')


if __name__ == '__main__':
    main()
