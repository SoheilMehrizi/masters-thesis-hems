"""Compatibility launcher; use scripts/simulation/validate_setup.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/simulation/validate_setup.py'), run_name="__main__")
