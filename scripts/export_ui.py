"""Compatibility launcher; use scripts/ui/export_ui.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/ui/export_ui.py'), run_name="__main__")
