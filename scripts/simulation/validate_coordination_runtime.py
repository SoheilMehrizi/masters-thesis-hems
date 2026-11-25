"""Verify matched end-to-end EV intervention and fallback across the topologies."""

import json

from hems_sim.controllers.agent_workflow import Topology
from hems_sim.controllers.rule_based import EV_SOC
from hems_sim.experiments.coordination_runtime import run_ev_coordination
from hems_sim.paths import ROOT


def main():
    normal = [run_ev_coordination(topology) for topology in Topology]
    assert all(row['status'] == 'verified' and row['delivery_attempts'] == 1 and row['verified_ev_fixture']
               for row in normal)
    assert all(row['opening'] == normal[0]['opening'] and row['settled'] == normal[0]['settled'] for row in normal)
    assert normal[0]['settled'][EV_SOC] > normal[0]['opening'][EV_SOC]
    assert len({row['evidence_id'] for row in normal}) == len(normal)
    for row in normal:
        aligned = row['aligned_outcomes']
        assert aligned['settled_step'] == 18 and abs(aligned['observed_minus_optimizer_kwh']) < .02
        assert all(item['status'] == 'prediction_unavailable' for item in aligned['twin_residuals'])
        assert row['usage']['model_calls'] == row['model_calls'] <= row['usage']['call_budget']
        assert row['usage']['solver_calls'] == 1
        branch, = row['twin_branches']
        label, rollout = branch['results'][0]
        assert label == 'nominal' and branch['supported'] and rollout['episode_id'] == row['episode_id']
        for twin in ('reference', 'operational'):
            assert rollout[twin][0]['battery']['status'] == 'predicted'
            assert rollout[twin][0]['battery']['energy_after_kwh'] == 0
        assert row['validated_dispatch']['evidence_id'] == row['evidence_id']
        assert all(event['evidence_ids'] == (row['evidence_id'],) for event in row['coordination']['events'])
        assert [sample['step'] for sample in row['observations']] == list(range(19))
    assert len({row['episode_id'] for row in normal}) == len(normal)
    cases = {
        'timeout': 'provider_unavailable', 'malformed': 'invalid_output', 'disagree': 'peer_disagreement',
        'revoked': 'actuator_authority_denied', 'missing': 'missing_coordinator_provider',
        'no_delivery': 'reconciliation_required', 'diagnostic_abstention': 'missing_evidence',
        'lost_acknowledgement': 'reconciliation_required', 'stale_evidence': 'stale_plan_binding',
        'invalid_schedule': 'missing complete candidate schedule',
    }
    failures = []
    for condition, reason in cases.items():
        row = run_ev_coordination(Topology.DECENTRALIZED, condition=condition)
        assert row['status'] == 'fallback' and row['reason'] == reason
        assert 'settled' not in row and row['observed_recovery'] is None
        assert row['delivery_attempts'] == int(condition in ('no_delivery', 'lost_acknowledgement'))
        failures.append(row)
    diagnoses = [run_ev_coordination(topology, condition='diagnostic_abstention') for topology in Topology]
    assert all(row['status'] == 'fallback' and row['reason'] == 'missing_evidence'
               and row['delivery_attempts'] == 0 for row in diagnoses)
    assert all(row['diagnosis']['step'] == row['opening_step'] for row in diagnoses)
    diagnostic_keys = ('topology', 'evidence_id', 'coordination', 'diagnosis', 'reason')
    report = dict(status='PASS', scope='isolated simulator EV-only scripted coordination',
                  matched_runs=normal, failure_cases=failures, held_out_used=False,
                  matched_diagnoses=[{key: row[key] for key in diagnostic_keys} for row in diagnoses])
    (ROOT / 'reports/setup/coordination_runtime_validation.json').write_text(
        json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'PASS {len(normal)} verified simulator topologies and {len(failures)} contained failures')


if __name__ == '__main__':
    main()
