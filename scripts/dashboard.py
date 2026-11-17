"""Compatibility launcher; use src/hems_sim/ui/dashboard.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src/hems_sim/ui/dashboard.py'), run_name="__main__")
