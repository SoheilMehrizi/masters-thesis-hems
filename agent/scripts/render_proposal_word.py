"""Compatibility launcher; canonical entry point: agent/scripts/documents/render_proposal_word.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[2] / 'agent/scripts/documents/render_proposal_word.py'), run_name="__main__")
