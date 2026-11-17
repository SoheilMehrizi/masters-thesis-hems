"""Compatibility launcher; canonical entry point: agent/scripts/documents/build_research_proposal_expanded.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[2] / 'agent/scripts/documents/build_research_proposal_expanded.py'), run_name="__main__")
