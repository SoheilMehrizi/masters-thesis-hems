"""Stable repository locations shared by simulator adapters and commands."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIMULATION_CONFIG = ROOT / 'configs/simulation/simulator.json'
SIMULATION_REQUIREMENTS = ROOT / 'environments/simulation/requirements.lock'
SETUP_REPORTS = ROOT / 'reports/setup'


def configuration_path(path=None):
    """Accept the former default config path without requiring a duplicate file."""
    if path is None:
        return SIMULATION_CONFIG
    candidate = Path(path)
    resolved = candidate.resolve() if candidate.is_absolute() else (ROOT / candidate).resolve()
    if resolved == ROOT / 'configs/simulator.json':
        return SIMULATION_CONFIG
    return candidate
