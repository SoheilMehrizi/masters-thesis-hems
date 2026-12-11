# Final results notebook, v2 (examiner edition)

Builds `notebooks/HEMS_Final_Results_v2.ipynb` from the committed result files in `reports/experiments/`
(no simulation is rerun). The original notebook (`HEMS_Final_Results.ipynb`, built by `../build_final_results.py`)
is left unchanged.

```
py -3.14 scripts/notebook/v2/build_v2.py
py -3.14 scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results_v2.ipynb
```

Requirements and Python version are the same as for v1 (see `../README.md`). Execution takes about 6–7 minutes.

## Structure

Chapters follow the research questions. Every experiment is one card:
Question → Why it matters → Setup → How to read the figure → figure/table → Key result → Interpretation → Caveats.
Task codes (P8.x) appear only in Appendix C.

| Part file | Chapter |
|---|---|
| `part00_setup.py` | Imports, data loading, palette, helpers (`forest`, `advantage`, `save`, `card`, `outcome`) |
| `part01_summary.py` | Executive summary (Chapter 0, headline figures) |
| `part02_design.py` | 1 Experimental design |
| `part03_h1.py` | 2 H1: does causal diagnosis improve recovery after faults? |
| `part04_h2.py` | 3 H2: is the causal model better than alternative diagnosers? |
| `part05_components.py` | 4 H3/H4 (Twin ranking, active probing), 5 H5 (local model takeover), 6 H-S1 (conditional plans) |
| `part06_ablations.py` | 7 Ablation studies |
| `part07_comparisons.py` | 8 Comparison with other approaches and literature baselines |
| `part08_robustness.py` | 9 Robustness to noise and model mismatch |
| `part09_safety_cost.py` | 10 Safety, decision quality and cost |
| `part10_llm.py` | 11 LLM backbones and agent design |
| `part11_synthesis.py` | 12 Synthesis: contribution map, verdicts, key findings, limitations |
| `part12_appendix.py` | Appendices A–C (tests, Twin parity, held-out details, reproduction, P-task register) |

`build_v2.py` executes the part files in order; each one adds cells through `md()`, `code()`, `card()` and `outcome()`.

## Figures

Each figure is saved as PNG and PDF to `reports/experiments/figures_v2/` as `figCC_NN_slug`, where `CC` is the
chapter and `NN` the figure number within it. Appendix figures are `figA_NN_slug`.

The colour roles are the same in every figure (Okabe–Ito):

| Colour | Role |
|---|---|
| vermilion | our full workflow |
| light orange | variants of our approach (robust variant, optional add-ons) |
| green | ablated workflow (one component removed) |
| blue | alternative diagnosers |
| grey | conventional and literature controllers |

The comparison forests are oriented so that **right = better for our approach**.

## Options

- `HEMS_RUN_TESTS=1`: Appendix A.1 runs the contract test suite. Without it, the appendix shows the latest
  `reports/setup/tests_*.txt`.
- `HEMS_RESULTS_DIR`: overrides the results directory. Use it for testing only.
