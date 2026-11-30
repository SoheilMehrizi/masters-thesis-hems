"""Notebook kernel that preserves the pinned simulator environment first."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
# Append, rather than prepend: pinned simulator NumPy/Torch dependencies win.
sys.path.append(str(ROOT / '.build-tmp/notebook-deps'))
from ipykernel.kernelapp import IPKernelApp

if __name__ == '__main__':
    IPKernelApp.launch_instance()
