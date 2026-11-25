"""Regenerate the P2 development evidence in dependency order."""

import subprocess
import sys
from pathlib import Path

from hems_sim.simulation.environment import ROOT


STEPS = (
    'validate_healthy_reference.py',
    'validate_preference_drift.py',
    'validate_forecast_error.py',
    'validate_degradation.py',
    'validate_plan_delivery.py',
    'validate_combined_degradation.py',
    'audit_shared_service.py',
    'validate_cascade.py',
    'validate_controller_view.py',
    'validate_benchmark_records.py',
    'validate_benchmark_sampling.py',
    'validate_benchmark_splits.py',
    'validate_ev_feasibility.py',
    'validate_recovery_witness.py',
    'validate_cohort_witnesses.py',
    'validate_package_scoring.py',
    'build_benchmark_manifest.py',
)


if __name__ == '__main__':
    directory = Path(__file__).resolve().parent
    for step in STEPS:
        print(step, flush=True)
        subprocess.run([sys.executable, str(directory / step)], cwd=ROOT, check=True)
