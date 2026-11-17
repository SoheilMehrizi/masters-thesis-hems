"""Compatibility launcher; canonical entry point: agent/scripts/literature/validate_literature_site.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[2] / 'agent/scripts/literature/validate_literature_site.py'), run_name="__main__")
