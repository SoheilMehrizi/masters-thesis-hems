"""Compatibility launcher; use scripts/simulation/smoke_test.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/simulation/smoke_test.py'), run_name="__main__")
