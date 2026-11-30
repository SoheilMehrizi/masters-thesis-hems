"""Execute every cell with the pinned Python kernel and save real outputs."""
import argparse
import os
from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / '.build-tmp/notebook-deps'))
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('notebook', nargs='?', default='notebooks/HEMS_Research_Workflow.ipynb')
    parser.add_argument('--timeout', type=int, default=7200)
    args = parser.parse_args()
    path = (ROOT / args.notebook).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Notebook must be inside the project')
    kernel_root = ROOT / '.build-tmp/jupyter/kernels'
    kernel_dir = kernel_root / 'hems-research'
    kernel_dir.mkdir(parents=True, exist_ok=True)
    spec = {'argv': [str(ROOT / '.venv/Scripts/python.exe'), str(ROOT / 'scripts/notebooks/kernel.py'),
                     '-f', '{connection_file}'], 'display_name': 'HEMS pinned Python 3.11', 'language': 'python',
            'env': {'MPLCONFIGDIR': str(ROOT / '.build-tmp/matplotlib'),
                    'IPYTHONDIR': str(ROOT / '.build-tmp/ipython'), 'PYTHONIOENCODING': 'utf-8'}}
    (kernel_dir / 'kernel.json').write_text(json.dumps(spec), encoding='utf-8')
    notebook = nbformat.read(path, as_version=4)
    manager = KernelManager(kernel_name='hems-research',
        kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernel_root)]))
    def progress(cell=None, cell_index=None, **_kwargs):
        if cell is not None and cell.cell_type == 'code':
            print(f'Executing cell {cell_index}', flush=True)
    client = NotebookClient(notebook, km=manager, timeout=args.timeout,
                            resources={'metadata': {'path': str(ROOT)}},
                            allow_errors=False, record_timing=True, on_cell_start=progress)
    try:
        client.execute()
    finally:
        nbformat.write(notebook, path)
    counts = [cell.execution_count for cell in notebook.cells if cell.cell_type == 'code']
    assert all(count is not None for count in counts)
    assert not any(output.output_type == 'error' for cell in notebook.cells if cell.cell_type == 'code' for output in cell.outputs)
    print(f'PASS {len(counts)} executed code cells: {path}', flush=True)


if __name__ == '__main__':
    main()
