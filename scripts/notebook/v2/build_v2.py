"""Builds notebooks/HEMS_Final_Results_v2.ipynb (see scripts/notebook/v2/README.md).

v2 reorganises the v1 results notebook by research question, uses one "experiment card" layout for every
section and redraws every figure with a shared style (our approach highlighted, comparators grouped by role,
every contrast drawn as "advantage of our approach"). It reads the same committed result files as v1 and
reruns no simulation. v1 (notebooks/HEMS_Final_Results.ipynb and its builder) is left unchanged.

    py -3.14 scripts/notebook/v2/build_v2.py
    py -3.14 scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results_v2.ipynb
"""
from pathlib import Path

import nbformat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
cells = []


def md(text):
    cells.append(nbformat.v4.new_markdown_cell(text.strip('\n')))


def code(text):
    cells.append(nbformat.v4.new_code_cell(text.strip('\n')))


def card(number, title, *, question, why, setup, read=None, level=2):
    """Opening half of an experiment card: what is asked, why, on which data, and how to read the figure."""
    parts = [f"{'#' * level} {number} {title}", f"> **Question.** {question.strip()}",
             f"**Why it matters.** {why.strip()}", f"**Setup.** {setup.strip()}"]
    if read:
        parts.append(f"**How to read the figure.** {read.strip()}")
    md('\n\n'.join(parts))


def outcome(*, key, interpretation, caveats=None):
    """Closing half of an experiment card: the one-line result, what it means, and its limits."""
    parts = [f"> **Key result.** {key.strip()}", f"**Interpretation.** {interpretation.strip()}"]
    if caveats:
        parts.append(f"**Caveats.** {caveats.strip()}")
    md('\n\n'.join(parts))


PARTS = ['part00_setup.py', 'part01_summary.py', 'part02_design.py', 'part03_h1.py', 'part04_h2.py',
         'part05_components.py', 'part06_ablations.py', 'part07_comparisons.py', 'part08_robustness.py',
         'part09_safety_cost.py', 'part10_llm.py', 'part11_synthesis.py', 'part12_appendix.py']
for name in PARTS:
    if (HERE / name).exists():
        exec((HERE / name).read_text(encoding='utf-8'))

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata['kernelspec'] = {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}
nb.metadata['language_info'] = {'name': 'python'}
out = ROOT / 'notebooks/HEMS_Final_Results_v2.ipynb'
nbformat.write(nb, out)
print('wrote', out, len(cells), 'cells')
