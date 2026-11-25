"""Index available development evidence without packaging private traces."""

import hashlib
import json

from hems_sim.simulation.environment import ROOT, configuration


ARTIFACTS = (
    'docs/research/BENCHMARK_DEVELOPMENT_DATA_CARD.md',
    'docs/research/BENCHMARK_SOURCE_AUDIT_V1.md',
    'configs/simulation/healthy_reference_v1.json',
    'configs/simulation/preference_drift_v1.json',
    'configs/simulation/forecast_error_v1.json',
    'configs/simulation/benchmark_split_candidate_v1.json',
    'configs/simulation/request_review_v1.json',
    'configs/simulation/cohort_fixture_v1.json',
    'reports/setup/healthy_reference_validation.json',
    'reports/setup/preference_drift_validation.json',
    'reports/setup/forecast_error_validation.json',
    'reports/setup/degradation_validation.json',
    'reports/setup/plan_delivery_validation.json',
    'reports/setup/combined_degradation_validation.json',
    'reports/setup/benchmark_record_validation.json',
    'reports/setup/benchmark_sampling_validation.json',
    'reports/setup/benchmark_split_validation.json',
    'reports/setup/ev_feasibility_validation.json',
    'reports/setup/recovery_witness_validation.json',
    'reports/setup/cohort_witness_validation.json',
    'reports/setup/benchmark_scoring_validation.json',
    'reports/setup/shared_service_probe.json',
    'reports/setup/cascade_validation.json',
    'reports/setup/controller_view_validation.json',
)


def main():
    digest = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ARTIFACTS}
    manifest = dict(version=1, status='development', citylearn_commit=configuration()['expected_commit'],
                    access='evaluator and development only', artifacts_sha256=digest)
    output = ROOT / 'reports/setup/benchmark_development_manifest.json'
    output.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'Indexed {len(digest)} development artifacts')


if __name__ == '__main__':
    main()
