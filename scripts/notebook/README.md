# Final results notebook builder

Builds and executes `notebooks/HEMS_Final_Results.ipynb` from the committed result files in
`reports/experiments/` (no simulation is rerun).

| File | Role |
|---|---|
| `build_final_results.py` | Parts I–VIII cells; execs the two part files below; inserts the written analyses |
| `part_heldout.py` | Part VII, held-out confirmatory test |
| `part_followup.py` | Part IX, follow-up studies (ablations, comfort handler, live studies, Jev, Kalman filter, backbones) |
| `readings.py` | Written analysis cells (dict `R`), including the task-status table and limitations |
| `execute_notebook.py` | Executes a notebook in place and lists cell errors |

```
python scripts/notebook/build_final_results.py
python scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results.ipynb
```

Requirements: pinned in `environments/notebook/requirements-results.txt` (`nbformat`, `nbclient`, `ipykernel`,
`jupyter_client`, `numpy`, `pandas`, `pyarrow`, `matplotlib`). The project `.venv` does not include the notebook
packages; the committed notebook was built and executed with the system Python 3.14.2 (`py -3.14`):
`py -3.14 -m pip install -r environments/notebook/requirements-results.txt`. The notebook finds the repository root from its own folder and reads
`reports/experiments/` (override with `HEMS_RESULTS_DIR` for testing only).
