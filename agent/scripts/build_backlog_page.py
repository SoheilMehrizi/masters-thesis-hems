"""Compatibility launcher; canonical entry point: agent/scripts/backlog/build_backlog_page.py."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().parents[2] / 'agent/scripts/backlog/build_backlog_page.py'), run_name="__main__")
