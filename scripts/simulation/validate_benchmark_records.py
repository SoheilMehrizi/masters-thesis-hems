"""Exercise the initial public/private boundary with actual matched traces."""

import json
import subprocess
import sys
import tempfile
from dataclasses import asdict
from hashlib import sha256

from hems_sim.simulation.benchmark_records import (
    EpisodeInput, EvaluatorRecord, RequestFeasibility, RunResult, observation_view, validate_bundle,
)
from hems_sim.simulation.environment import ROOT


def main():
    evidence = json.loads((ROOT / 'reports/setup/combined_degradation_validation.json').read_text())
    pairs = evidence['results']['earlier_deadline_and_delay']
    control = pairs['control']['trace']
    candidate = pairs['joint']['trace']
    assert candidate['rows'][:17] == control['rows'][:17]
    assert candidate['initial_observation'] == control['initial_observation']
    # Compare under the same earlier-deadline contract. The preference-only
    # branch is the counterfactual for the joint branch's delivery delay.
    preference_only = pairs['left_only']
    joint = pairs['joint']
    assert preference_only['trace']['rows'][:17] == joint['trace']['rows'][:17]
    assert preference_only['departure']['step'] == joint['departure']['step'] == 19
    assert preference_only['departure']['target'] == joint['departure']['target'] == .8
    delivery_effect = joint['departure']['soc'] - preference_only['departure']['soc']
    assert delivery_effect < 0
    names = candidate['observation_names']
    values = candidate['initial_observation'][0]
    observation = observation_view(names, values)
    masked = observation_view(names, values, missing=('electrical_storage_soc',))
    assert masked == {k: v for k, v in observation.items() if k != 'electrical_storage_soc'}
    public = EpisodeInput('b-2f9a', 'While occupied, keep the home between 22.5 and 23.5 °C. '
                         'Have the EV at least 80% charged by the start of simulation step 31.',
                         1, (22.5, 23.5), 31, .8, 0, 72, observation,
                         {'ev_charge': 7.2, 'stationary_storage': 1.61}, ('plan_charge',))
    assessment = RequestFeasibility('undetermined', 0, 72, 'fixture-v1',
                                    ('Nominal winter scenario',), ('One fixed-policy replay',))
    private = EvaluatorRecord(public.episode_id, 'b-3c1d', ({'kind': 'delayed_delivery', 'step': 17},),
                              assessment, 'undetermined')
    result = RunResult(public.episode_id, 'fixture-policy', 'completed')
    validate_bundle(public, private, result)
    public_bytes = json.dumps(asdict(public), sort_keys=True, allow_nan=False)
    assert public_bytes == json.dumps(asdict(EpisodeInput(**json.loads(public_bytes))), sort_keys=True)
    public_record = json.loads(public_bytes)
    assert not {'true_events', 'request_feasibility', 'recovery_eligibility', 'matched_control_id',
                'plan', 'selected_interventions'} & public_record.keys()
    assert 'delayed_delivery' not in public_bytes and 'predicted_' not in public_bytes
    # Changing evaluator truth cannot change the controller payload.
    alternative = EvaluatorRecord(public.episode_id, private.matched_control_id, (),
                                  private.request_feasibility, private.recovery_eligibility)
    validate_bundle(public, alternative, result)
    assert public_bytes == json.dumps(asdict(public), sort_keys=True, allow_nan=False)
    # The reference policy process receives only the serialized episode. Its
    # working directory contains no run, evaluator or simulator artifacts.
    worker = '''import json, sys
episode = json.load(sys.stdin)
assert not {'true_events', 'matched_control_id', 'request_feasibility'} & episode.keys()
print(json.dumps({'episode_id': episode['episode_id'], 'status': 'abstained'}))
'''
    with tempfile.TemporaryDirectory() as workdir:
        outputs = [subprocess.run([sys.executable, '-I', '-S', '-c', worker], cwd=workdir,
                                  input=public_bytes, capture_output=True, text=True, check=True).stdout
                   for _ in (private, alternative)]
    assert outputs[0] == outputs[1]
    assert json.loads(outputs[0]) == {'episode_id': public.episode_id, 'status': 'abstained'}
    for invalid in [{**asdict(public), 'true_events': []}, {**asdict(public), 'ev_target_soc': 80},
                    {**asdict(public), 'initial_observation': {'future_load': 1.}},
                    {**asdict(public), 'history': [{'step': 1, 'observations': observation}]},
                    {**asdict(public), 'forecasts': [{'issue_step': 1, 'target_step': 2, 'values': {}}]}]:
        try:
            EpisodeInput(**invalid)
        except (TypeError, ValueError):
            pass
        else:
            raise AssertionError('Accepted invalid or private controller input')
    output = ROOT / 'outputs/p2-records'
    for name, data in [('controller/episode.json', asdict(public)),
                       ('evaluator/episode.json', asdict(private)), ('runs/result.json', asdict(result))]:
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, allow_nan=False), encoding='utf-8')
    findings = dict(status='PASS', omitted_channels=len(names)-len(observation),
                    matched_prefix_transitions=17,
                    paired_delivery_effect_soc=delivery_effect,
                    public_only_worker_replay_exact=True,
                    public_sha256=sha256(public_bytes.encode()).hexdigest(),
                    public_record=asdict(public), masked_observation=masked,
                    limitations=['Trusted fixture worker receives only public input over stdin.',
                                 'This worker configuration does not sandbox arbitrary code.'])
    (ROOT / 'reports/setup/benchmark_record_validation.json').write_text(
        json.dumps(findings, indent=2, allow_nan=False), encoding='utf-8')
    print('PASS public/private fixture validation')


if __name__ == '__main__':
    main()
