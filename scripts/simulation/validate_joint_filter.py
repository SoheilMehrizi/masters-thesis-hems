"""Check the proposed P5.3 representation against synthetic analytic cases."""

import hashlib
import json
from dataclasses import replace
from math import isclose, prod
from itertools import product

from hems_sim.diagnosis.joint_filter import (EvidenceStamp, JointFilter, JointState, Likelihood,
                                             StateSpace, TransitionKernel)
from hems_sim.paths import ROOT


def same(actual, expected):
    assert len(actual) == len(expected)
    assert all(isclose(a, b, abs_tol=1e-12, rel_tol=0) for a, b in zip(actual, expected, strict=True))


def rejects(call, expected):
    try:
        call()
    except ValueError as error:
        assert expected in str(error), error
    else:
        raise AssertionError(f'Expected rejection: {expected}')


def main():
    raw = (ROOT / 'configs/simulation/causal_graph_structure_v1.json').read_bytes()
    graph_id = json.loads(raw)['version'] + ':' + hashlib.sha256(raw).hexdigest()
    battery, mismatch = 'battery_efficiency_loss', 'operational_efficiency_mismatch'
    space = StateSpace(graph_id, (
        JointState('healthy'), JointState('battery-only', (battery,)),
        JointState('model-only', (mismatch,)), JointState('joint', (battery, mismatch)),
        JointState('other', unmodeled=True),
    ))
    filter_ = JointFilter(space)
    prior = (0.5, 0.2, 0.1, 0.1, 0.1)
    initial = filter_.initialize(0, prior)
    identity = tuple(((index, 1.0),) for index in range(len(space.states)))
    kernel = TransitionKernel(space.space_id, 0, 'synthetic-context',
                              (((0, 0.8), (3, 0.2)), *identity[1:]))
    predicted = filter_.advance(initial, kernel)
    same(predicted.probabilities, (0.4, 0.2, 0.1, 0.2, 0.1))
    assert predicted.last_kernel_id == kernel.kernel_id
    likelihood = Likelihood(space.space_id, 1, 'synthetic-likelihood-v1', (EvidenceStamp('public-1', 1),),
                            (0.25, 0.5, 1.0, 2.0, 0.5))
    updated = filter_.condition(predicted, likelihood)
    posterior = updated.posterior
    assert updated.status == 'conditioned' and posterior.last_likelihood_id == likelihood.likelihood_id
    same(posterior.probabilities, tuple(weight / 0.75 for weight in (0.1, 0.1, 0.1, 0.4, 0.05)))
    joint = filter_.probability(posterior, all_causes=(battery, mismatch))
    marginal_product = prod(filter_.probability(posterior, all_causes=(cause,)) for cause in (battery, mismatch))
    assert joint > marginal_product
    assert isclose(filter_.probability(posterior, unmodeled=True), 0.05 / 0.75)

    checks = ['explicit simultaneous state and dependent joint probability', 'known one-step posterior',
              'unmodeled-cause mass', 'provenance IDs preserved']
    next_kernel = replace(kernel, source_step=1, context_id='next-context')
    next_prior = filter_.advance(posterior, next_kernel)
    next_likelihood = replace(likelihood, decision_step=2, evidence=(EvidenceStamp('late-public-2', 2),),
                              weights=(0.8, 0.2, 1.0, 0.5, 0.4))
    computed = filter_.condition(next_prior, next_likelihood).posterior
    mass = [0.0] * len(space.states)
    matrix = [dict(row) for row in kernel.rows]
    for first, second, third in product(range(len(space.states)), repeat=3):
        mass[third] += (prior[first] * matrix[first].get(second, 0.0) * likelihood.weights[second]
                        * matrix[second].get(third, 0.0) * next_likelihood.weights[third])
    same(computed.probabilities, tuple(value / sum(mass) for value in mass))
    checks.append('two-step posterior agrees with independent path enumeration')

    neutral = filter_.condition(predicted, replace(likelihood, weights=(1.0,) * 5))
    same(neutral.posterior.probabilities, predicted.probabilities)
    impossible = filter_.condition(predicted, replace(likelihood, weights=(0.0,) * 5))
    assert impossible.status == 'inconsistent_evidence' and impossible.posterior is None
    assert not predicted.conditioned and not predicted.assimilated_ids
    checks.extend(('neutral evidence preserves ambiguity', 'zero-support evidence returns no posterior'))

    tiny = filter_.initialize(1, (.5, .5, 0, 0, 0))
    high_contrast = filter_.condition(tiny, replace(likelihood, weights=(1e-300, 1e300, 0, 0, 0))).posterior
    carry = filter_.advance(high_contrast, replace(next_kernel, rows=identity))
    recovered = filter_.condition(carry, replace(next_likelihood, weights=(1e300, 1e-300, 0, 0, 0))).posterior
    same(recovered.probabilities, (.5, .5, 0, 0, 0))
    checks.append('log-space update recovers probability after extreme likelihood ratios')

    rejects(lambda: filter_.condition(predicted, replace(likelihood, evidence=(EvidenceStamp('future', 2),))),
            'future')
    rejects(lambda: filter_.condition(posterior, likelihood), 'assimilated')
    rejects(lambda: filter_.condition(next_prior, replace(next_likelihood, evidence=likelihood.evidence)), 'assimilated')
    rejects(lambda: filter_.advance(predicted, kernel), 'boundary')
    rejects(lambda: filter_.advance(initial, replace(kernel, rows=(((0, .2),), *identity[1:]))), 'transition')
    rejects(lambda: filter_.initialize(0, (.5, .5, .5, 0, 0)), 'normalized')
    rejects(lambda: filter_.condition(predicted, replace(likelihood, space_id='different-model')), 'state space')
    checks.extend(('future and duplicate evidence rejection', 'stale or malformed kernel and prior rejection',
                   'mismatched state-space rejection'))

    # Finite log likelihoods can lie below the smallest positive linear float.
    log_first = replace(likelihood, decision_step=0, evidence=(EvidenceStamp('small-score', 0),),
                        weights=(), log_weights=(0, -1000, None, None, None))
    faded = filter_.condition(initial, log_first).posterior
    assert faded.probabilities[1] == 0 and faded.log_probabilities[1] is not None
    assert faded.log_probabilities[2] is None
    carried = filter_.advance(faded, replace(kernel, rows=identity))
    log_second = replace(log_first, decision_step=1, evidence=(EvidenceStamp('counterevidence', 1),),
                         log_weights=(-1000, 0, None, None, None))
    same(filter_.condition(carried, log_second).posterior.probabilities, (.5 / .7, .2 / .7, 0, 0, 0))
    neutral = replace(log_first, log_weights=(-1e300,) * len(space.states))
    same(filter_.condition(initial, neutral).posterior.probabilities, initial.probabilities)
    checks.append('finite log likelihood support survives linear underflow and common score offsets')

    report = dict(status='PASS', scope='synthetic arithmetic; no causal calibration', graph_id=graph_id,
                  checks=checks, states=[state.state_id for state in space.states],
                  prior=prior, predicted=predicted.probabilities, posterior=posterior.probabilities,
                  two_step_posterior=computed.probabilities, joint_probability=joint,
                  product_of_marginals=marginal_product, kernel_id=kernel.kernel_id,
                  likelihood_id=likelihood.likelihood_id)
    (ROOT / 'reports/setup/joint_filter_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(checks)} joint filtering checks')


if __name__ == '__main__':
    main()
