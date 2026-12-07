"""Execute a notebook in place and report cell errors.

    python scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results.ipynb [out.ipynb]
"""
import sys, os, nbformat
from nbclient import NotebookClient
path = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else path
nb = nbformat.read(path, as_version=4)
client = NotebookClient(nb, timeout=3600, kernel_name='python3', allow_errors=True,
                        resources={'metadata': {'path': os.path.dirname(path)}})
client.execute()
nbformat.write(nb, out)
errs = []
for i, c in enumerate(nb.cells):
    for o in c.get('outputs', []):
        if o.get('output_type') == 'error':
            errs.append((i, o['ename'], o['evalue'][:300]))
print('errors:', len(errs))
for e in errs: print(e)
