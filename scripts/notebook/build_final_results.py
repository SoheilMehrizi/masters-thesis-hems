"""Builds notebooks/HEMS_Final_Results.ipynb (see scripts/notebook/README.md).

Code and markdown cells are defined here and in part_heldout.py / part_followup.py (exec'd in order);
the written analysis cells come from readings.py (dict R). Then execute it with execute_notebook.py.

    python scripts/notebook/build_final_results.py
    python scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results.ipynb
"""
import runpy
from pathlib import Path

import nbformat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
READINGS = runpy.run_path(str(HERE / 'readings.py'))['R']
cells = []


def md(text):
    cells.append(nbformat.v4.new_markdown_cell(text.strip('\n')))


def code(text):
    cells.append(nbformat.v4.new_code_cell(text.strip('\n')))


def reading(key):
    if key in READINGS:
        md(READINGS[key])


md(r'''
# Causal, Twin-assisted LLM home energy management — experiment workflow and results

**Final results notebook of the thesis (development evidence and the held-out confirmatory test).** This single notebook replaces the
earlier workflow notebooks (`HEMS_Research_Workflow*.ipynb`) and results notebooks
(`HEMS_Experiment_Results*.ipynb`). It documents how the experiments were set up and run, then reports
every executed experiment, ablation study and comparison. A written analysis follows every table and
figure.

| Part | Content |
|---|---|
| **I. Experiment workflow** | research questions and hypotheses, data split and the held-out lock, closed-loop architecture, contract tests, Twin parity, calibrated components, study matrix, run completion |
| **II. Main experiments** | primary endpoint H1 (handover cohort), confirmatory-family preview, subgroups, onset cohort, secondary outcomes, trajectories, diagnostic performance (H2), cause families |
| **III. Ablation studies** | component ablations, active probing (H4), Twin ranking (H3), sensor-aware calibration, look-ahead and conditional plans (H-S1), fault timing, season and seed sensitivity |
| **IV. Comparisons** | robustness to degraded sensing and models, adaptive-model baseline (H2c), adapted literature controllers, ten-house generalisation |
| **V. Live LLM studies** | live pilots, repeatability across six models, live replication of H1 |
| **VI. Safety, regret and cost** | safety-gate outcomes, counterfactual regret replay (P8.14), computational overhead |
| **VII. Held-out confirmatory test** | protocol freeze, held-out data, confirmatory verdicts (H1, H2a–H4, onset co-primary), test-house generalisation, method comparison |
| **VIII. Synthesis** | hypothesis verdicts, key findings, limitations, task status |
| **IX. Follow-up studies** | completed ablations, the realistic-condition drop, direct LLM scheduling (P8.7), live topologies (P8.6), Jev delegation (H5) |

> **Scope of the results.** Parts II–VI use the 8 *development* windows. They are development evidence: they show
> the direction and size of the effects, but they are not confirmatory tests. **Part VII** is the single confirmatory
> test. It ran on the 8 held-out test windows and three held-out test houses, after the P8 protocol and analysis
> plan were frozen and committed (`protocol_freeze_v1`, 2026-12-05). The campaigns use a scripted LLM stand-in; live
> models appear only in Part V.
''')
md(r'''
### Reproduce

```powershell
.\.venv\Scripts\python.exe scripts\simulation\calibrate_thermal_mismatch.py      # FIT windows -> plant_mismatch_v1
.\.venv\Scripts\python.exe scripts\simulation\fit_reference_diagnosers.py        # FIT/CALIBRATION -> reference_diagnosers_v1
.\.venv\Scripts\python.exe scripts\simulation\build_handover_cohort_v3.py        # neutral handover cohort v3
.\.venv\Scripts\python.exe scripts\simulation\train_la_upahem_home.py --workers 10   # LA-UPAHEM actors
.\.venv\Scripts\python.exe scripts\simulation\run_campaign.py --plan v2 --campaign campaign_v3 --workers 14 `
    --studies main,robustness,sensor_aware,onset,tariff,hs1,h4,adaptive,ablation,realistic,paper_baselines,handover_v3,houses
.\.venv\Scripts\python.exe scripts\simulation\summarize_campaign.py outputs\campaign\campaign_v3 reports\experiments\campaign_v3
.\.venv\Scripts\python.exe scripts\simulation\replay_counterfactual.py --horizon 3
```

The notebook reads only the compact tables written by `summarize_campaign.py`
(`reports/experiments/campaign_v3_runs.csv.gz`, `_diagnosis.csv.gz`, `_extras.json`); the raw
per-run records stay in `outputs/campaign/campaign_v3/` (not versioned). Figures are also saved to
`reports/experiments/figures/`. Inference unit: the physical window (reference house) or the house
then the window (multi-building, two-stage bootstrap). Intervals are percentile bootstrap intervals
(4,000 resamples) over **8 development windows**: development precision, not confirmatory tests.
''')

code(r'''
import json, os, sys, warnings
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch
from IPython.display import display
warnings.filterwarnings('ignore', category=FutureWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)
warnings.filterwarnings('ignore', category=RuntimeWarning)

ROOT = Path.cwd()
while not (ROOT / 'pyproject.toml').exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / 'src'))
from hems_sim.evaluation.diagnostic_metrics import expected_calibration_error

DATA = Path(os.environ.get('HEMS_RESULTS_DIR', ROOT / 'reports/experiments'))  # override only for testing
FIGURES = DATA / 'figures'
FIGURES.mkdir(parents=True, exist_ok=True)
REFERENCE = 'resstock-amy2018-2021-release-1-102040'

# Validated categorical slots (light mode), fixed order, never cycled.
BLUE, ORANGE, AQUA, YELLOW, PURPLE, SLATE = '#257de0', '#f47230', '#00b894', '#f2a600', '#8e5bd6', '#5f6b7a'
INK, MUTED, GRID = '#191919', '#666666', '#e6e6e6'
SEQUENTIAL = LinearSegmentedColormap.from_list('blue_seq', ['#f4f8fd', '#9dc8f7', '#338ced', '#1757ac', '#0e3d7e'])
plt.rcParams.update({
    'figure.dpi': 110, 'savefig.dpi': 130, 'font.size': 10, 'axes.titlesize': 11,
    'axes.edgecolor': '#bdbdbd', 'axes.labelcolor': INK, 'xtick.color': MUTED, 'ytick.color': INK,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
    'grid.linewidth': .8, 'axes.axisbelow': True, 'legend.frameon': False})
pd.set_option('display.precision', 3)
pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 40)
pd.set_option('display.max_rows', 120)


def save(fig, name):
    fig.savefig(FIGURES / f'{name}.png', bbox_inches='tight', facecolor='white')
''')

code(r'''
METHOD_LABEL = {
    'full': 'Full workflow', 'full_active': 'Full + active probing', 'full_causal': 'Full + causal candidates',
    'full_robust': 'Full + robust when uncertain', 'no_twin_ranking': 'No Twin ranking',
    'diagnosis_free': 'Diagnosis-free', 'optimizer_only': 'Optimizer only',
    'rule_diagnosis': 'Rule diagnosis', 'bayesian_diagnosis': 'Bayesian diagnosis',
    'dbn_diagnosis': 'DBN diagnosis (ref. paper)', 'eecl_diagnosis': 'EECL diagnosis (ref. paper)',
    'agentic_fdd_diagnosis': 'Agentic FDD (ref. paper)', 'adaptive_model': 'Adaptive model (no SCM)',
    'rule_based': 'Rule-based HEMS', 'el_makroum': 'El Makroum et al. (adapted)',
    'la_upahem': 'LA-UPAHEM (adapted)', 'full_lookahead': 'Full + 3-h look-ahead',
    'full_conditional': 'Full + conditional 3-step plans', 'oracle_witness': 'Oracle witness*'}
METHOD_ORDER = ['full', 'full_active', 'full_causal', 'full_robust', 'no_twin_ranking', 'diagnosis_free',
                'optimizer_only', 'rule_diagnosis', 'bayesian_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
                'agentic_fdd_diagnosis', 'adaptive_model', 'rule_based']
DIAGNOSER_ORDER = ['full', 'rule_diagnosis', 'bayesian_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
                   'agentic_fdd_diagnosis']
DIAGNOSER_COLOR = dict(zip(DIAGNOSER_ORDER, (BLUE, ORANGE, AQUA, YELLOW, PURPLE, SLATE)))
VARIANT_LABEL = {
    'no_abstention': 'no abstention/unknown', 'no_confounded': 'no confounded status',
    'd2': '+ D2 diagnosis check', 'd2_no_abstention': '+ D2, no abstention', 'd2_no_confounded': '+ D2, no confounded',
    'twin_unsynced': 'open-loop (unsynchronized) Twin', 'blocking_gate': 'blocking gate'}
FAMILY_ORDER = ['healthy', 'equipment, catalogue', 'simultaneous, catalogue', 'cascading, catalogue',
                'intermittent, catalogue', 'equipment, off-catalogue severity', 'equipment, outside catalogue',
                'sensor fault, outside catalogue', 'forecast error', 'preference drift', 'delivery failure']
CONDITION_LABEL = {'clean': 'clean', 'noise_low': 'low noise', 'noise_high': 'high noise',
                   'twin_mismatch': 'device Twin mismatch', 'thermal_mismatch_plant': 'plant–Twin thermal mismatch',
                   'realistic': 'realistic (confirmatory)'}

frame = pd.read_csv(DATA / 'campaign_v3_runs.csv.gz', low_memory=False)
frame['variant'] = frame['variant'].fillna('')
frame['family'] = pd.Categorical(frame['family'], FAMILY_ORDER, ordered=True)
diag = pd.read_csv(DATA / 'campaign_v3_diagnosis.csv.gz', low_memory=False)
diag['variant'] = diag['variant'].fillna('')
extras = json.loads((DATA / 'campaign_v3_extras.json').read_text())
compared = frame[frame.method != 'oracle_witness']
print(f"{len(frame):,} assigned runs, {int((frame.status != 'completed').sum())} not completed; "
      f"{len(diag):,} diagnosed post-onset hours; code versions: "
      f"{[(c['code'] or {}).get('commit', '?')[:8] + (' (dirty)' if (c['code'] or {}).get('dirty') else '') for c in extras['code_versions']]}")
''')

code(r'''
def paired(data, reference, comparison, metric,
           keys=('condition', 'building', 'window', 'seed', 'scenario', 'onset_step', 'tariff')):
    keys = list(keys)
    a = data[data.method == reference].drop_duplicates(keys).set_index(keys)[metric]
    b = data[data.method == comparison].drop_duplicates(keys).set_index(keys)[metric]
    joined = pd.concat([a.rename('reference'), b.rename('comparison')], axis=1).dropna()
    joined['diff'] = joined['comparison'] - joined['reference']
    return joined.reset_index()


def cluster_bootstrap(diffs, reps=4000, seed=7, return_draws=False):
    """Mean difference; 95% percentile interval. One house: resample windows. Several houses:
    two-stage (houses, then windows within each sampled house)."""
    if len(diffs) == 0:
        return (np.nan, np.nan, np.nan, np.array([])) if return_draws else (np.nan, np.nan, np.nan)
    rng = np.random.default_rng(seed)
    houses = {h: [g['diff'].to_numpy() for _, g in part.groupby('window')] for h, part in diffs.groupby('building')}
    keys = list(houses)
    draws = np.empty(reps)
    for r in range(reps):
        chosen = keys if len(keys) == 1 else [keys[i] for i in rng.integers(0, len(keys), len(keys))]
        values = []
        for h in chosen:
            groups = houses[h]
            values.extend(groups[i] for i in rng.integers(0, len(groups), len(groups)))
        draws[r] = np.concatenate(values).mean()
    low, high = np.percentile(draws, [2.5, 97.5])
    mean = float(diffs['diff'].mean())
    return (mean, float(low), float(high), draws) if return_draws else (mean, float(low), float(high))


def contrasts(data, reference, comparisons, metrics, label=METHOD_LABEL):
    rows = []
    for comparison in comparisons:
        for metric in metrics:
            d = paired(data, reference, comparison, metric)
            if not len(d):
                continue
            mean, low, high = cluster_bootstrap(d)
            higher_is_better = metric in ('verified_recovery', 'restored', 'ev_deadline_met')
            rows.append(dict(comparison=label.get(comparison, comparison), metric=metric, pairs=len(d),
                             windows=d['window'].nunique(), houses=d['building'].nunique(),
                             mean_diff=mean, ci_low=low, ci_high=high,
                             better=int(((d['diff'] > 1e-6) if higher_is_better else (d['diff'] < -1e-6)).sum()),
                             worse=int(((d['diff'] < -1e-6) if higher_is_better else (d['diff'] > 1e-6)).sum())))
    return pd.DataFrame(rows)


def per_method(data, metric, methods):
    rows = []
    for method in methods:
        sub = data[data.method == method].dropna(subset=[metric]).assign(diff=lambda t: t[metric])
        if not len(sub):
            continue
        mean, low, high = cluster_bootstrap(sub)
        rows.append(dict(method=METHOD_LABEL.get(method, method), key=method, value=mean, ci_low=low, ci_high=high,
                         n=len(sub)))
    return pd.DataFrame(rows)


def holm(pvalues):
    order = np.argsort(pvalues)
    adjusted, running = np.empty(len(pvalues)), 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def dot_interval(ax, table, labels, *, value='mean_diff', low='ci_low', high='ci_high', color=BLUE, zero=True):
    y = np.arange(len(table))[::-1]
    ax.hlines(y, table[low], table[high], color=color, linewidth=2)
    ax.plot(table[value], y, 'o', color=color, markersize=7, markeredgecolor='white', markeredgewidth=1.5)
    ax.set_yticks(y, labels)
    if zero:
        ax.axvline(0, color='#9c9c9c', linewidth=1)
    ax.grid(axis='y', visible=False)


def label_methods(index):
    return [METHOD_LABEL.get(m, m) for m in index]
''')

# ================================================================ PART I
md(r'''
---
# Part I — Experiment workflow

## I.1 Research questions and hypotheses

The thesis asks whether an LLM home energy manager that **diagnoses faults causally** (a dynamic
structural causal model, SCM) and **checks its candidate actions on a synchronised digital Twin**,
behind an **independent safety gate**, recovers the home's service contract after equipment faults
better than the same agent without these components.

| ID | Hypothesis (direction tested) | Contrast on verified recovery | Status in the protocol |
|---|---|---|---|
| **H1** | Causal diagnosis improves recovery over diagnosis-free replanning | full − diagnosis-free | confirmatory (primary) |
| H2a | The SCM beats a rule-based diagnoser | full − rule diagnosis | secondary (Holm family) |
| H2b | The SCM beats a Bayesian diagnoser | full − Bayesian diagnosis | secondary (Holm family) |
| H2c | The SCM beats online model adaptation without a causal model | full − adaptive model | secondary (Holm family) |
| H3 | Twin ranking of candidates improves recovery | full − no Twin ranking | secondary (Holm family) |
| H4 | Active probing improves on passive diagnosis | active − passive | secondary (Holm family) |
| H-S1 | Conditional multi-step plans improve on single actions | conditional − single action | supplementary |

**Primary endpoint:** *verified recovery*, using the P8.12 scorer. An episode counts as recovered when the
comfort, EV-deadline and device contract is met again, and stays met, by a cutoff that an independent
**oracle witness** with full knowledge of the fault has shown to be reachable. Episodes the witness
cannot recover are *infeasible* and are excluded from the recovery endpoint (but kept for comfort
and cost). **Secondary endpoints:** comfort violation (°C·h), EV shortfall (kWh), terminal-adjusted
energy cost, peak import, diagnostic accuracy, coverage and calibration, safety-gate events, regret.
''')

md(r'''
## I.2 Data split and the held-out lock

The plant is CityLearn 3.2.0 with ResStock 2018 AMY homes. Each episode is a 72-hour window with
24 h of look-back. The approved split `stratified_split_v2` assigns two physical windows per season
to each of four roles. The roles are FIT (parameter fitting), CALIBRATION (threshold and model selection), DEVELOPMENT (Parts II–VI) and TEST
(locked during development; run once, after the protocol freeze, in Part VII). The inference unit is the physical window. Seeds and repeated model calls are nested within
it.
''')
code(r'''
def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))

split = read('configs/simulation/stratified_split_v2.json')
assert split['test_access_enabled'] is False, 'held-out access must stay disabled'
used = sorted({int(str(w).split(':')[-1]) for w in frame['window'].dropna().unique()})
assert not set(used) & set(split['physical_group_starts']['test']), 'a test window appears in the results'
ROLE_COLOR = {'fit': SLATE, 'calibration': AQUA, 'development': BLUE, 'test': ORANGE}
fig, ax = plt.subplots(figsize=(12.5, 2.6))
for i, (role, starts) in enumerate(split['physical_group_starts'].items()):
    for s in starts:
        ax.add_patch(plt.Rectangle((s, 3 - i - .35), 72, .7, color=ROLE_COLOR[role]))
ax.set_yticks(range(4), list(split['physical_group_starts'])[::-1]); ax.set_ylim(-.6, 3.6)
ax.set_xlim(0, 8760); ax.set_xlabel('hour of year 2018 (window start; each bar = 72 h)')
for month_start, name in zip(range(0, 8760, 730), 'JFMAMJJASOND'):
    ax.text(month_start + 365, 3.75, name, ha='center', fontsize=7, color=MUTED)
ax.grid(axis='y', visible=False)
ax.set_title('Physical windows by role (stratified_split_v2): test windows never run in development', loc='left')
fig.tight_layout(); save(fig, '00_data_split'); plt.show()
print('Development windows used in this notebook:', used)
print('Test windows (never run in the development campaign; Part VII only):', split['physical_group_starts']['test'])
print('Houses in the results:', frame['building'].nunique(), '| climates:', sorted(frame['climate'].dropna().unique()))
''')
reading('split')

# ---------------------------------------------------------------- 1 design
md(r'''
## I.3 Closed-loop architecture and compared methods

| Method | Definition | Isolates |
|---|---|---|
| Full workflow | Dynamic-SCM diagnosis → candidates under the most likely cause → Twin ranking over the belief → (scripted) LLM choice at D1/D5 → independent gate; tariff look-ahead | reference |
| Full + active probing | Full, plus value-based selection of one bounded probe (`probe_policy_v2`) | H4 |
| Full + causal candidates / + robust when uncertain | candidates under every supported cause / worst-case ranking when the diagnosis abstains | uncertainty handling |
| No Twin ranking | candidates in policy order, no Twin evaluation | H3 |
| Diagnosis-free / Optimizer only | plans as if the home were healthy (with / without the agent step) | H1 |
| Rule / Bayesian diagnosis | diagnostic engine substituted | H2a / H2b |
| DBN / EECL / Agentic FDD diagnosis | reference-paper diagnosers fitted on FIT, selected on CALIBRATION windows (`reference_diagnosers_v1`) | H2 (supplementary) |
| Adaptive model | online re-estimation of five device parameters, no causal model, no abstention | **H2c** |
| Rule-based HEMS | thermostat and EV rules (v1 rules on every house) | conventional reference |
| El Makroum et al. / LA-UPAHEM (adapted) | paper controllers on the scenarios their papers cover | paper baselines |
| *Oracle witness* | *evaluator-only: true fault and severity; labels recoverability, never compared* | cohorts |

**Primary cohort (`handover_cohort_v3`, approved 2026-12-04):** every development fault episode hands
over at onset + 3 h after a prefix run by the evaluator-only shared fallback controller; the runtime
certifies the identical plant state by digest. **Confirmatory condition:** `realistic` = low sensor
noise + device Twin mismatch + plant–Twin thermal bias selected on FIT windows. Verified recovery uses
the P8.12 scorer with the draft parameters (3-h window, cutoff = horizon − 3 h, EV tolerance 0.01 kWh).
''')
code(r'''
fig, ax = plt.subplots(figsize=(12.5, 3.6))
ax.set_xlim(0, 100); ax.set_ylim(0, 30); ax.axis('off')
steps = [('Measurements\n(noisy sensors)', 2), ('Dynamic SCM\ndiagnosis +\nabstention', 18), ('Candidate\ngeneration', 34),
         ('Twin ranking\nover the belief', 50), ('LLM decision\nD1 route · D2 check\nD5 choice', 66),
         ('Independent\nsafety gate', 82)]
for text, x in steps:
    ax.add_patch(FancyBboxPatch((x, 13), 14, 10, boxstyle='round,pad=0.4', facecolor='#eef5fd', edgecolor=BLUE))
    ax.text(x + 7, 18, text, ha='center', va='center', fontsize=8.5, color=INK)
for (_, a), (_, b) in zip(steps, steps[1:]):
    ax.annotate('', xy=(b - .6, 18), xytext=(a + 14.6, 18), arrowprops=dict(arrowstyle='->', color=MUTED))
ax.add_patch(FancyBboxPatch((82, 1), 14, 7, boxstyle='round,pad=0.4', facecolor='#fff3eb', edgecolor=ORANGE))
ax.text(89, 4.5, 'Plant (CityLearn)\nfault injected', ha='center', va='center', fontsize=8.5)
ax.annotate('', xy=(89, 8.6), xytext=(89, 12.4), arrowprops=dict(arrowstyle='->', color=MUTED))
ax.annotate('', xy=(9, 12.4), xytext=(81.4, 4.5), arrowprops=dict(arrowstyle='->', color=MUTED,
            connectionstyle='arc3,rad=-0.12'))
ablations = [(25, 'H1: removed (diagnosis-free)\nH2: rule / Bayes / DBN / EECL / FDD\nH2c: adaptive model'),
             (41, 'causal / robust\ncandidates'), (57, 'H3: no Twin ranking\nopen-loop Twin'),
             (73, 'D2 on/off · no abstention\nno confounded status'), (89, 'blocking gate')]
for x, text in ablations:
    ax.text(x, 27.5, text, ha='center', va='center', fontsize=7.5, color=PURPLE)
ax.text(1, 1.5, 'Purple: what each ablation or comparator changes. The plant loop closes every hour.',
        fontsize=8, color=MUTED)
ax.set_title('Closed-loop workflow and where the compared methods differ', loc='left')
save(fig, '01_workflow_diagram')
plt.show()
''')
reading('design')

md(r'''
## I.4 Contract tests: what the runtime guarantees before any experiment counts

The unit-test suite checks the experimental contracts: authority checks after selection, the evidence
time boundary (no future rows or latent simulator state in agent inputs), fail-closed behaviour for EV
disconnection and storage saturation, refusal to execute held-out or invalid assignments, the P8.12
scorer fixtures, the handover-cohort state digest and the D1 routing rules. The cell runs the whole
suite: simulation, tooling and UI tests. Set `RUN_TESTS = False` to show the last recorded result instead.
''')
code(r'''
import re, subprocess, time
RUN_TESTS = True
python = ROOT / '.venv/Scripts/python.exe'
if RUN_TESTS and python.exists():
    t0 = time.time()
    total = 0
    for suite in ('tests/simulation', 'tests/tooling', 'tests/ui'):
        proc = subprocess.run([str(python), '-m', 'unittest', 'discover', '-s', suite, '-t', '.'],
                              cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')
        log = proc.stdout + proc.stderr
        summary = [line for line in log.splitlines() if re.match(r'^(Ran |OK|FAILED|ERROR:|FAIL:)', line)]
        total += int(re.search(r'Ran (\d+)', log).group(1))
        print(f'{suite}: exit code {proc.returncode};', ' | '.join(summary))
        assert proc.returncode == 0, log[-2000:]
    print(f'{total} tests passed in {time.time() - t0:.0f} s')
else:
    log = (ROOT / 'reports/setup/tests_20261205.txt').read_text(encoding='utf-8', errors='replace')
    print('recorded result (reports/setup/tests_20261205.txt)')
    print('\n'.join(line for line in log.splitlines() if re.match(r'^(Ran |OK|FAILED)', line)))
modules = sorted(p.stem for p in (ROOT / 'tests').glob('*/test_*.py'))
print(f'{len(modules)} test modules:', ', '.join(m.replace('test_', '') for m in modules))
''')
reading('tests')

md(r'''
## I.5 Digital Twin parity

The Twin rebuilds its recurrent thermal memory from authorised measurements only, and never copies the
simulator's hidden tensors. Before the Twin is allowed to rank candidates, its one-step replay must match the
plant on nominal (fault-free) windows from each role.
''')
code(r'''
twin = read('reports/setup/recurrent_home_twin_validation.json')
assert twin['held_out_used'] is False
parity = pd.DataFrame(twin['rows']).set_index(['split', 'start'])
display(parity.map(lambda v: f'{v:.2e}'))
fig, ax = plt.subplots(figsize=(8, 2.8))
x = np.arange(len(parity))
for offset, column, color, label in ((-.2, 'replay_max_abs_c', BLUE, 'replay, max |ΔT| (°C)'),
                                     (.2, 'ac_bus_max_abs_kwh', AQUA, 'AC bus, max |ΔE| (kWh)')):
    ax.bar(x + offset, parity[column], width=.38, color=color, label=label)
ax.set_yscale('log'); ax.set_xticks(x, [f'{s} {t}' for s, t in parity.index]); ax.legend(fontsize=8)
ax.set_title('Twin vs plant one-step parity on nominal windows (log scale)', loc='left')
fig.tight_layout(); save(fig, '02_twin_parity'); plt.show()
''')
reading('twin')

# ---------------------------------------------------------------- 3 calibrated components
md(r'''
## I.6 Components calibrated before the campaign (FIT / CALIBRATION windows only)

Plant–Twin thermal mismatch, reference-paper diagnosers, the neutral handover cohort v3 and the
LA-UPAHEM actors. None of these used development or held-out windows.
''')
code(r'''
mismatch = read('configs/simulation/plant_mismatch_v1.json')
cand = pd.DataFrame(mismatch['candidates']).T.astype(float)
cand.index = cand.index.astype(float)
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.3), gridspec_kw=dict(width_ratios=[1, 1.25]))
ax = axes[0]
ax.plot(cand.index, cand.rmse_c, 'o-', color=BLUE, linewidth=2)
ax.axhline(mismatch['target_rmse_c'], color=ORANGE, linestyle='--', linewidth=1)
ax.text(cand.index.max(), mismatch['target_rmse_c'], ' target 0.3 °C', color=ORANGE, va='bottom', ha='right', fontsize=8)
ax.axvline(mismatch['selected_bias'], color='#9c9c9c', linewidth=1)
ax.text(mismatch['selected_bias'], cand.rmse_c.max() * .9, f" selected {mismatch['selected_bias']}", fontsize=8, color=MUTED)
ax.set_xlabel('plant thermal bias'); ax.set_ylabel('one-hour Twin RMSE, °C')
ax.set_title('Plant–Twin thermal mismatch (FIT windows)', loc='left')
fit = read('reports/setup/reference_diagnosers_fit.json')
houses_fit = fit.get('houses', fit)
rows = []
for house, entry in houses_fit.items():
    if not isinstance(entry, dict) or 'eecl_structure' not in entry:
        continue
    rows.append(dict(house=house[-6:], rows=entry.get('rows'), dbn_threshold=entry['dbn_choice'][0],
                     dbn_cpt=entry['dbn_choice'][1], eecl_epsilon=entry['eecl_epsilon'],
                     **{f'EECL parents: {k}': ', '.join(v) for k, v in entry['eecl_structure'].items()}))
fit_table = pd.DataFrame(rows)
parents = Counter(p for s in (e['eecl_structure'] for e in houses_fit.values() if isinstance(e, dict) and 'eecl_structure' in e)
                  for v in s.values() for p in v)
ax = axes[1]
items = sorted(parents.items(), key=lambda kv: kv[1])
ax.barh([k for k, _ in items], [v for _, v in items], color=BLUE, height=.6)
ax.set_xlabel('times chosen as a parent (5 fault nodes × 10 houses)')
ax.set_title('EECL learned parents across houses', loc='left'); ax.grid(axis='y', visible=False)
fig.tight_layout(); save(fig, '03_calibrated_components'); plt.show()
print('Thermal-mismatch candidates (FIT windows):')
display(cand.round(3))
print('Reference-paper diagnosers per house:')
display(fit_table)
''')
reading('mismatch')
code(r'''
cohort = read('configs/simulation/handover_cohort_v3.json')
entries = pd.DataFrame(cohort['entries'])
entries['building'] = entries['building'].fillna(REFERENCE)
print(f"handover_cohort_v3: {cohort['counts']}; prefix controller {cohort['prefix_controller']}, "
      f"handover delay {cohort['handover_delay_h']} h")
display(entries.groupby('condition').agg(entries=('scenario', 'size'),
                                         violating_at_handover=('violating_at_handover', 'sum'),
                                         houses=('building', 'nunique'), scenarios=('scenario', 'nunique')))
display((entries.groupby(['scenario', 'condition']).violating_at_handover.mean().unstack() * 100).round(0)
        .rename(columns=lambda c: f'% violating at handover ({c})'))
actors = read('configs/simulation/la_upahem_actors_v1.json')['houses']
actor_rows = [dict(house=h[-6:], band=b, comfort_band=str(a['band']), selected=a['selected'],
                   comfort_dh=a['calibration_metrics']['comfort_degree_hours'],
                   import_cost=a['calibration_metrics']['import_cost'],
                   violation_intervals=a['calibration_metrics']['comfort_violation_intervals'],
                   meets_band=a['calibration_metrics']['meets_calibration_band'])
              for h, v in actors.items() for b, a in v.items()]
print('LA-UPAHEM actors (full paper budget 5 rounds × 5 candidates × 90 episodes; calibration metrics):')
pd.DataFrame(actor_rows).pivot_table(index='house', columns='band', values=['comfort_dh', 'import_cost']).round(2)
''')
reading('components')

md(r'''
## I.7 Study matrix: what was run

The campaign (`campaign_v3`) is a set of studies. Each study crosses methods with scenarios,
development windows, seeds and conditions. The heat map counts the assigned runs per study and
method. Empty cells are combinations that the study design does not include.
''')
code(r'''
STUDY_PURPOSE = {
    'main': 'onset cohort, clean, all methods (reference house)', 'realistic': 'onset cohort, confirmatory condition',
    'handover_v3': 'PRIMARY: handover cohort v3, clean + realistic, 10 houses', 'ablation': 'component ablations',
    'robustness': 'noise / Twin mismatch / plant thermal mismatch', 'sensor_aware': 'sensor-aware SCM calibration',
    'h4': 'active probing (H4)', 'hs1': 'look-ahead and conditional plans (H-S1)', 'onset': 'fault-timing sensitivity',
    'tariff': 'one-hour planner vs tariff look-ahead', 'adaptive': 'adaptive-model baseline (H2c)',
    'paper_baselines': 'El Makroum / LA-UPAHEM (adapted)', 'houses': 'nine further development houses'}
matrix = frame.pivot_table(index='study', columns='method', values='id', aggfunc='size')
matrix = matrix[[m for m in METHOD_ORDER + ['full_lookahead', 'full_conditional', 'el_makroum', 'la_upahem', 'oracle_witness']
                 if m in matrix.columns]]
matrix = matrix.reindex([s for s in STUDY_PURPOSE if s in matrix.index])
fig, ax = plt.subplots(figsize=(13, 5.6))
values = matrix.to_numpy(dtype=float)
image = ax.imshow(np.log10(values), cmap=SEQUENTIAL, aspect='auto')
for i in range(values.shape[0]):
    for j in range(values.shape[1]):
        if not np.isnan(values[i, j]):
            ax.text(j, i, f'{int(values[i, j]):,}', ha='center', va='center', fontsize=6.5,
                    color='white' if np.log10(values[i, j]) > .6 * np.nanmax(np.log10(values)) else INK)
ax.set_xticks(range(matrix.shape[1]), label_methods(matrix.columns), rotation=40, ha='right', fontsize=8)
ax.set_yticks(range(matrix.shape[0]), matrix.index); ax.grid(False)
ax.set_title(f'Assigned runs per study and method ({len(frame):,} runs in total)', loc='left')
fig.tight_layout(); save(fig, '02b_study_matrix'); plt.show()
design = frame.groupby('study').agg(runs=('id', 'size'), methods=('method', 'nunique'), scenarios=('scenario', 'nunique'),
                                    windows=('window', 'nunique'), seeds=('seed', 'nunique'), houses=('building', 'nunique'),
                                    conditions=('condition', lambda c: ', '.join(sorted(c.dropna().unique()))))
design.insert(0, 'purpose', pd.Series(STUDY_PURPOSE))
design.reindex([s for s in STUDY_PURPOSE if s in design.index])
''')
reading('matrix')

md(r'''
## I.8 Run completion and safety across the whole campaign
''')
code(r'''
completion = (frame.groupby(['study', 'status']).size().unstack(fill_value=0).assign(assigned=lambda t: t.sum(axis=1)))
display(completion)
failed = frame[frame.status != 'completed']
if len(failed):
    display(failed.groupby(['study', 'method']).size().rename('failed runs').to_frame())
    print(failed.error.astype(str).str.slice(0, 160).value_counts().head(10))
safety = compared.groupby('method').agg(
    runs=('id', 'size'), failed=('status', lambda s: int((s != 'completed').sum())),
    physical_violation_intervals=('physical_violations', 'sum'),
    authority_violation_intervals=('authority_violations', 'sum'),
    fallback_intervals=('fallback_intervals', 'sum'))
safety = safety.reindex([m for m in METHOD_ORDER + ['el_makroum', 'la_upahem', 'full_lookahead', 'full_conditional']
                         if m in safety.index])
safety.index = label_methods(safety.index)
print(f"All studies: {int(compared.physical_violations.sum())} physical and "
      f"{int(compared.authority_violations.sum())} authority violation intervals in {len(compared):,} compared runs.")
safety
''')
reading('completion')

# ---------------------------------------------------------------- 4 primary
md(r'''
---
# Part II — Main experiments

## II.1 Primary endpoint (H1) on the neutral handover cohort v3 (reference house)

Every method takes over the same certified state at onset + 3 h. Recoverability is labelled by the
oracle witness from that state. `realistic` is the confirmatory condition; `clean` is a development
reference.
''')
code(r'''
handover = frame[(frame.study == 'handover_v3') & (frame.building == REFERENCE)]
H_METHODS = [m for m in METHOD_ORDER if m in set(handover.method)]
print('Cohort labels from the oracle witness (full-workflow rows):')
display(handover[handover.method == 'full'].groupby(['condition', 'cohort']).size().unstack(fill_value=0))
primary_tables = {}
fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), sharey=True)
for ax, condition in zip(axes, ('realistic', 'clean')):
    rec = handover[(handover.condition == condition) & (handover.cohort == 'reactive, recoverable')]
    table = per_method(rec, 'verified_recovery', H_METHODS)
    primary_tables[condition] = table
    dot_interval(ax, table.rename(columns={'value': 'mean_diff'}), table['method'], zero=False,
                 color=BLUE if condition == 'realistic' else SLATE)
    ax.set_xlim(-.02, 1.02)
    ax.set_title(f'{CONDITION_LABEL[condition]}: verified recovery', loc='left')
    ax.set_xlabel('share of recoverable episodes restored by the cutoff')
fig.text(.01, -.02, 'Handover cohort v3, reference house, 8 development windows × 2 seeds; 95% window-cluster intervals.',
         fontsize=8, color=MUTED)
fig.tight_layout(); save(fig, '04_primary_handover_recovery'); plt.show()
pd.concat({c: t.set_index('method')[['n', 'value', 'ci_low', 'ci_high']] for c, t in primary_tables.items()}, axis=1).round(3)
''')
reading('4_1')
code(r'''
handover_contrasts = {}
for condition in ('realistic', 'clean'):
    part = handover[handover.condition == condition]
    rec = part[part.cohort == 'reactive, recoverable']
    table = pd.concat([contrasts(rec, 'full', [m for m in H_METHODS if m != 'full'], ['verified_recovery']),
                       contrasts(part[part.cohort.isin(['reactive, recoverable', 'reactive, infeasible'])], 'full',
                                 [m for m in H_METHODS if m != 'full'], ['comfort_dh', 'ev_shortfall_kwh', 'cost'])])
    handover_contrasts[condition] = table
    print(f'--- {CONDITION_LABEL[condition]}: method − full ---')
    display(table.pivot_table(index='comparison', columns='metric', values='mean_diff', sort=False).round(3))
fig, axes = plt.subplots(1, 3, figsize=(13, 4.8), sharey=True)
table = handover_contrasts['realistic']
shown = [METHOD_LABEL[m] for m in H_METHODS if m not in ('full', 'rule_based')]
for ax, (metric, title, note) in zip(axes, [('verified_recovery', 'Verified recovery', 'positive = better'),
                                            ('comfort_dh', 'Comfort °C·h', 'negative = better'),
                                            ('cost', 'Cost (terminal-adjusted)', 'negative = cheaper')]):
    sub = table[(table.metric == metric) & table.comparison.isin(shown)].reset_index(drop=True)
    dot_interval(ax, sub, sub['comparison'])
    ax.set_title(f'{title}: method − full', loc='left'); ax.set_xlabel(note)
fig.text(.01, -.02, 'Realistic condition, handover cohort v3. Rule-based HEMS omitted from the plot (see table).',
         fontsize=8, color=MUTED)
fig.tight_layout(); save(fig, '05_primary_contrasts_realistic'); plt.show()
handover_contrasts['realistic'].round(3)
''')
reading('primary')

md(r'''
## II.2 Development preview of the confirmatory family (H1–H4)

H1 (full vs diagnosis-free) is confirmatory; H2a (rule), H2b (Bayesian), H2c (adaptive model), H3 (no
Twin ranking) and H4 (active vs passive) form the secondary Holm family. One-sided bootstrap p-values
for "full better than comparator" on verified recovery, realistic condition. **This is a dress
rehearsal of the analysis on development data, not a test**. The confirmatory test on the held-out
windows is in Part VII.
''')
code(r'''
FAMILY = [('H1', 'diagnosis_free'), ('H2a', 'rule_diagnosis'), ('H2b', 'bayesian_diagnosis'),
          ('H2c', 'adaptive_model'), ('H3', 'no_twin_ranking'), ('H4', 'full_active')]
rows = []
rec = handover[(handover.condition == 'realistic') & (handover.cohort == 'reactive, recoverable')]
for name, comparison in FAMILY:
    d = paired(rec, 'full', comparison, 'verified_recovery')
    if not len(d):
        continue
    mean, low, high, draws = cluster_bootstrap(d, return_draws=True)
    # H4 asks whether ACTIVE is better than passive: sign flipped
    p = float((draws <= 0).mean()) if name == 'H4' else float((draws >= 0).mean())
    rows.append(dict(hypothesis=name, contrast=f"full − {METHOD_LABEL[comparison]}" if name != 'H4'
                     else 'active − passive', pairs=len(d), estimate=-mean if name != 'H4' else mean,
                     ci_low=-high if name != 'H4' else low, ci_high=-low if name != 'H4' else high, p_one_sided=p))
family = pd.DataFrame(rows)
secondary = family.hypothesis != 'H1'
family.loc[secondary, 'p_holm'] = holm(family.loc[secondary, 'p_one_sided'].to_numpy())
fig, ax = plt.subplots(figsize=(9, 3.2))
dot_interval(ax, family.rename(columns={'estimate': 'mean_diff'}), [f'{h}: {c}' for h, c in zip(family.hypothesis, family.contrast)])
for yi, (_, r) in zip(np.arange(len(family))[::-1], family.iterrows()):
    tag = f"p = {r.p_one_sided:.3f}" if r.hypothesis == 'H1' else f"p_Holm = {r.p_holm:.3f}"
    ax.text(ax.get_xlim()[1], yi, ' ' + tag, va='center', fontsize=8, color=MUTED)
ax.set_xlabel('difference in verified recovery (positive = hypothesis direction)')
ax.set_title('Confirmatory family preview, realistic handover cohort', loc='left')
fig.tight_layout(); save(fig, '05b_family_preview'); plt.show()
family.round(4)
''')
reading('family')

md(r'''
## II.3 Subgroups: episodes already violating at handover, and all ten houses

`violating_at_handover` is recorded, never used to select episodes. The multi-house version uses the
two-stage bootstrap (houses, then windows).
''')
code(r'''
rows = []
for condition in ('realistic', 'clean'):
    for subgroup, value in (('already violating', 1.), ('not yet violating', 0.)):
        part = handover[(handover.condition == condition) & (handover.cohort == 'reactive, recoverable')
                        & (handover.violating_at_handover == value)]
        for comparison in ('diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'rule_diagnosis'):
            d = paired(part, 'full', comparison, 'verified_recovery')
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(condition=condition, subgroup=subgroup, comparison=METHOD_LABEL[comparison],
                                 pairs=len(d), full=d.reference.mean(), comparator=d.comparison.mean(),
                                 diff=mean, ci_low=low, ci_high=high))
subgroups = pd.DataFrame(rows)
display(subgroups.round(3))
fig, ax = plt.subplots(figsize=(9, 3.6))
sub = subgroups[subgroups.comparison == 'Diagnosis-free'].reset_index(drop=True)
dot_interval(ax, sub.rename(columns={'diff': 'mean_diff'}), [f'{c} · {g} (n={n})' for c, g, n in zip(sub.condition, sub.subgroup, sub.pairs)])
ax.set_xlabel('diagnosis-free − full, verified recovery'); ax.set_title('H1 by handover subgroup', loc='left')
fig.tight_layout(); save(fig, '05c_subgroups'); plt.show()
''')
reading('subgroup_violating')
code(r'''
all_houses = frame[frame.study == 'handover_v3']
rows = []
for condition in ('realistic', 'clean'):
    rec = all_houses[(all_houses.condition == condition) & (all_houses.cohort == 'reactive, recoverable')]
    for comparison in ('diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'rule_diagnosis', 'dbn_diagnosis',
                       'eecl_diagnosis', 'agentic_fdd_diagnosis', 'no_twin_ranking', 'rule_based'):
        d = paired(rec, 'full', comparison, 'verified_recovery')
        if len(d):
            mean, low, high = cluster_bootstrap(d)
            rows.append(dict(condition=condition, comparison=METHOD_LABEL[comparison], houses=d.building.nunique(),
                             pairs=len(d), full=d.reference.mean(), comparator=d.comparison.mean(),
                             diff=mean, ci_low=low, ci_high=high))
print('All ten houses (two-stage bootstrap, houses then windows):')
handover_houses = pd.DataFrame(rows)
handover_houses.round(3)
''')
reading('subgroup')

# ---------------------------------------------------------------- 5 onset cohort
md(r'''
## II.4 Co-primary onset cohort (time zero = fault onset)

Main study (clean, 24 scenarios) and the `realistic` study (same jobs under the confirmatory condition).
''')
code(r'''
onset_cohort = pd.concat([frame[(frame.study == 'main')], frame[(frame.study == 'realistic')],
                          frame[(frame.study == 'adaptive')]])  # adaptive model, clean, same jobs as main
rows = []
for condition in ('clean', 'realistic'):
    part = onset_cohort[(onset_cohort.condition == condition) & (onset_cohort.method != 'oracle_witness')]
    rec = part[part.cohort == 'reactive, recoverable']
    t = per_method(rec, 'verified_recovery', [m for m in METHOD_ORDER if m in set(rec.method)])
    t['condition'] = condition
    rows.append(t)
onset_recovery = pd.concat(rows).pivot_table(index='method', columns='condition', values='value', sort=False)
onset_recovery = onset_recovery.reindex([METHOD_LABEL[m] for m in METHOD_ORDER if METHOD_LABEL[m] in onset_recovery.index])
fig, ax = plt.subplots(figsize=(9, 4.6))
y = np.arange(len(onset_recovery))
ax.barh(y - .2, onset_recovery['clean'], height=.38, color=SLATE, label='clean')
ax.barh(y + .2, onset_recovery['realistic'], height=.38, color=BLUE, label='realistic')
ax.set_yticks(y, onset_recovery.index); ax.invert_yaxis(); ax.set_xlim(0, 1.05); ax.grid(axis='y', visible=False)
ax.set_xlabel('verified recovery, recoverable fault episodes'); ax.legend(loc='lower right')
ax.set_title('Onset cohort: verified recovery by method and condition', loc='left')
fig.tight_layout(); save(fig, '06_onset_recovery'); plt.show()
display(onset_recovery.round(3))
onset_contrasts = {}
for condition in ('clean', 'realistic'):
    part = onset_cohort[onset_cohort.condition == condition]
    rec = part[part.cohort == 'reactive, recoverable']
    onset_contrasts[condition] = contrasts(rec, 'full', [m for m in METHOD_ORDER if m != 'full' and m in set(rec.method)],
                                           ['verified_recovery', 'comfort_dh', 'cost'])
onset_contrasts['realistic'].round(3)
''')
reading('onset')

# ---------------------------------------------------------------- 6 secondary outcomes
md(r'''
## II.5 Secondary outcomes by scenario (comfort, EV service, cost)

Onset cohort, reference house. One heat map per condition: rows are scenarios grouped by family, columns are methods.
''')
code(r'''
for condition in ('clean', 'realistic'):
    part = onset_cohort[onset_cohort.condition == condition]
    methods = ['oracle_witness'] + [m for m in METHOD_ORDER if m in set(part.method)]
    pivot = (part.groupby(['scenario', 'method'])['comfort_dh'].mean().unstack().reindex(columns=methods))
    order = [s for s in frame.scenario.unique()]
    fam = frame.drop_duplicates('scenario').set_index('scenario')['family']
    pivot = pivot.loc[sorted(pivot.index, key=lambda s: (fam[s], s))]
    CAP = 25
    fig, ax = plt.subplots(figsize=(13, 8.8))
    image = ax.imshow(pivot.to_numpy(dtype=float), cmap=SEQUENTIAL, aspect='auto', vmin=0, vmax=CAP)
    ax.set_xticks(range(len(methods)), label_methods(methods), rotation=35, ha='right')
    ax.set_yticks(range(len(pivot.index)), pivot.index); ax.grid(False)
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.iat[i, j]
            if pd.notna(v):
                ax.text(j, i, f'{v:.1f}', ha='center', va='center', fontsize=7, color='white' if v > .55 * CAP else INK)
    fig.colorbar(image, ax=ax, shrink=.6, label='mean comfort violation, °C·h (colour capped at 25)', extend='max')
    ax.set_title(f'Comfort violation by scenario and method — onset cohort, {CONDITION_LABEL[condition]}', loc='left')
    fig.text(.01, .01, '* evaluator-only witness with the true fault; not a compared method', fontsize=8, color=MUTED)
    fig.tight_layout(); save(fig, f'07_comfort_heatmap_{condition}'); plt.show()
part = onset_cohort[(onset_cohort.condition == 'realistic') & (onset_cohort.method != 'oracle_witness')]
secondary = part[part.cohort.isin(['reactive, recoverable', 'reactive, infeasible', 'unknown cause', 'preference change'])]
secondary = secondary.groupby('method').agg(comfort_dh=('comfort_dh', 'mean'), ev_deadline_met=('ev_deadline_met', 'mean'),
                                            ev_shortfall_kwh=('ev_shortfall_kwh', 'mean'), cost=('cost', 'mean'),
                                            peak_import_kwh=('peak_import_kwh', 'mean'))
secondary = secondary.reindex([m for m in METHOD_ORDER if m in secondary.index]); secondary.index = label_methods(secondary.index)
print('Realistic condition, disturbed cohorts (recoverable, infeasible, unknown cause, preference change):')
secondary.round(3)
''')
reading('secondary')

# ---------------------------------------------------------------- 7 trajectories
md(r'''
## II.6 Example trajectories

Single episodes (window, seed) chosen to illustrate the mechanism; the grey band is the comfort contract, the dashed line the fault onset.
''')
code(r'''
traj = pd.DataFrame(extras['trajectories'])
def get(study, scenario, method, condition='clean'):
    sub = traj[(traj.study == study) & (traj.scenario == scenario) & (traj.method == method) & (traj.condition == condition)]
    return sub.iloc[0] if len(sub) else None
panels = [('main', 'heating_capacity_065', 'clean', 'temperature', 'Heating capacity −35% (winter 984), clean', '°C'),
          ('realistic', 'heating_capacity', 'realistic', 'temperature', 'Heating capacity −50% (winter 984), realistic', '°C'),
          ('main', 'ev_power', 'clean', 'ev_soc', 'EV charger −50% (summer 4344): EV state of charge', '%'),
          ('main', 'sequential_heating_then_ev', 'clean', 'temperature', 'Cascade: heating −50%, then EV −50% at +4 h', '°C')]
fig, axes = plt.subplots(2, 2, figsize=(12.5, 7.2))
for ax, (study, scenario, condition, field, title, unit) in zip(axes.ravel(), panels):
    reference = get(study, scenario, 'full', condition)
    if reference is None:
        ax.set_visible(False); continue
    if field == 'temperature':
        ax.axhspan(reference['contract']['comfort_low_c'], reference['contract']['comfort_high_c'], color='#efefef', zorder=0)
    for method, color in (('full', BLUE), ('diagnosis_free', ORANGE), ('adaptive_model', PURPLE), ('rule_based', AQUA)):
        r = get(study, scenario, method, condition)
        if r is None:
            continue
        rows = [x for x in r['rows'] if field != 'ev_soc' or x['ev_connected']]
        ax.plot([x['local'] + 1 for x in rows], [x[field] * (100 if field == 'ev_soc' else 1) for x in rows],
                color=color, linewidth=2, label=METHOD_LABEL[method])
    if field == 'ev_soc':
        target = reference['contract']['ev_target_soc'] * 100
        ax.axhline(target, color='#9c9c9c', linewidth=1)
    ax.axvline(reference['onset'], color='#9c9c9c', linestyle='--', linewidth=1)
    ax.set_title(title, loc='left'); ax.set_xlabel('local hour'); ax.set_ylabel(unit)
axes[0, 0].legend(fontsize=8, loc='lower right'); axes[0, 1].legend(fontsize=8, loc='lower left')
fig.tight_layout(); save(fig, '08_trajectories'); plt.show()
''')
reading('trajectories')

# ---------------------------------------------------------------- 8 diagnosis
md(r'''
## II.7 Diagnostic performance: SCM vs rule, Bayesian and reference-paper diagnosers (H2)

Hour-level after onset. *coverage* = share of representable hours with an emitted cause;
*correct_or_withheld* also credits withholding a cause for faults outside the catalogue (PV output,
battery capacity, temperature-sensor bias).
''')
code(r'''
def scores(d):
    rep = d[d.representable]
    emitted = rep[rep.emitted]
    healthy = d[d.scenario == 'healthy']
    return pd.Series(dict(hours=len(d), coverage=rep.emitted.mean(),
                          accuracy_when_emitted=emitted.correct.mean() if len(emitted) else np.nan,
                          accuracy_all_hours=rep.correct.mean(), correct_or_withheld=d.correct_or_withheld.mean(),
                          false_alarm_rate=healthy.false_alarm.mean() if len(healthy) else np.nan,
                          truth_in_class=rep.truth_in_class.mean()))
dsel = diag[diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')]
diag_scores = {}
for study, condition in (('main', 'clean'), ('realistic', 'realistic')):
    part = dsel[(dsel.study == study) & (dsel.condition == condition) & (dsel.building == REFERENCE)]
    t = part.groupby('method').apply(scores).reindex([m for m in DIAGNOSER_ORDER if m in set(part.method)])
    t.index = label_methods(t.index)
    diag_scores[condition] = t
    print(f'--- {CONDITION_LABEL[condition]} ---'); display(t.round(3))
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.8), sharey=True)
for ax, metric, title in ((axes[0], 'accuracy_when_emitted', 'Accuracy when a cause is emitted'),
                          (axes[1], 'coverage', 'Coverage (hours with an emitted cause)')):
    labels = list(diag_scores['clean'].index)
    y = np.arange(len(labels))
    ax.barh(y - .2, diag_scores['clean'][metric], height=.38, color=SLATE, label='clean')
    ax.barh(y + .2, diag_scores['realistic'].reindex(labels)[metric], height=.38, color=BLUE, label='realistic')
    ax.set_yticks(y, labels); ax.invert_yaxis(); ax.set_xlim(0, 1.05); ax.grid(axis='y', visible=False)
    ax.set_title(title, loc='left')
axes[1].legend(loc='lower right')
fig.tight_layout(); save(fig, '09_diagnoser_accuracy'); plt.show()
''')
reading('8_1')
code(r'''
by_family = (dsel[(dsel.study == 'realistic') & dsel.representable].groupby(['family', 'method'])
             .apply(lambda d: d[d.emitted].correct.mean() if d.emitted.any() else np.nan).unstack())
by_family = by_family.reindex([f for f in FAMILY_ORDER if f in by_family.index])
by_family = by_family[[m for m in DIAGNOSER_ORDER if m in by_family.columns]]
by_family.columns = label_methods(by_family.columns)
print('Realistic condition: accuracy when emitted, by scenario family')
display(by_family.round(3))
ttd = compared[(compared.study.isin(['main', 'realistic'])) & compared.method.isin(DIAGNOSER_ORDER) & compared.ttd_reached.notna()]
ttd_summary = ttd.groupby(['condition', 'method']).agg(episodes=('ttd_reached', 'size'), reached_share=('ttd_reached', 'mean'),
                                                        median_hours=('ttd_hours', 'median')).round(2)
ttd_summary = ttd_summary.rename(index=METHOD_LABEL, level=1)
print('Time to supported diagnosis (hours from onset until the exact true cause set is first emitted):')
ttd_summary
''')
reading('8_2')
code(r'''
bins = np.linspace(0, 1, 11)
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.3), sharey=True)
ece_rows = []
for ax, (study, condition) in zip(axes, (('main', 'clean'), ('realistic', 'realistic'))):
    rel = dsel[(dsel.study == study) & (dsel.condition == condition) & dsel.top_prob.notna()].copy()
    rel['bin'] = np.clip(np.digitize(rel.top_prob, bins) - 1, 0, 9)
    ax.plot([0, 1], [0, 1], color='#9c9c9c', linewidth=1, linestyle='--')
    for method, part in rel.groupby('method'):
        table = part.groupby('bin').agg(confidence=('top_prob', 'mean'), accuracy=('top_correct', 'mean'), n=('top_correct', 'size'))
        ece = expected_calibration_error(part.top_prob, part.top_correct.astype(bool))
        ece_rows.append(dict(condition=condition, method=METHOD_LABEL[method], hours=len(part), ece=ece,
                             mean_confidence=part.top_prob.mean(), accuracy=part.top_correct.mean()))
        shown = table[table.n >= 30]
        ax.plot(shown.confidence, shown.accuracy, 'o-', color=DIAGNOSER_COLOR.get(method, SLATE), markersize=4,
                label=f'{METHOD_LABEL[method]} (ECE {ece:.2f})')
    ax.set_title(f'Reliability, {CONDITION_LABEL[condition]}', loc='left'); ax.set_xlabel('top-hypothesis probability')
    ax.legend(fontsize=7, loc='upper left')
axes[0].set_ylabel('share correct')
fig.tight_layout(); save(fig, '10_reliability'); plt.show()
print('Diagnosers whose output is not a distribution over the 10 SCM hypotheses are not in this plot.')
pd.DataFrame(ece_rows).round(3)
''')
reading('diagnosis')

# ---------------------------------------------------------------- 10 P8.3 causes
md(r'''
## II.8 Single, simultaneous, cascading, intermittent and sensor causes (P8.3)

Onset cohort, realistic condition. The temperature-sensor bias is outside every diagnoser's catalogue:
the right answer is to withhold a cause (abstain / unknown), not to name an equipment fault.
''')
code(r'''
part = onset_cohort[(onset_cohort.condition == 'realistic') & onset_cohort.method.isin(
    ['full', 'full_robust', 'diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'dbn_diagnosis'])]
fam = part.groupby(['family', 'method'], observed=True).agg(comfort_dh=('comfort_dh', 'mean'),
                                                            recovery=('verified_recovery', 'mean'),
                                                            ev_met=('ev_deadline_met', 'mean')).unstack()
display(fam.round(2))
sensor = diag[(diag.scenario == 'temperature_sensor_bias') & diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')
              & diag.study.isin(['main', 'realistic'])]
status = (sensor.assign(named=lambda d: d.emitted & ~d.correct_or_withheld)
          .groupby(['condition', 'method']).agg(hours=('local', 'size'), withheld=('correct_or_withheld', 'mean'),
                                                named_equipment_fault=('named', 'mean')))
status = status.rename(index=METHOD_LABEL, level=1)
print('Temperature-sensor bias: share of post-onset hours in which each diagnoser withholds a cause vs names an equipment fault')
display(status.round(3))
cascade = diag[(diag.scenario == 'sequential_heating_then_ev') & diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')
               & (diag.study == 'realistic')]
print('Cascade (heating at onset, EV at +4 h): exact cause-set accuracy when emitted, before/after the second fault')
cascade = cascade.merge(frame[['window', 'seed']].drop_duplicates(), on=['window', 'seed'])
cascade['phase'] = np.where(cascade.groupby(['method', 'window', 'seed']).local.rank(method='first') <= 4,
                            'heating only (first 4 h)', 'heating + EV')
(cascade[cascade.emitted].groupby(['method', 'phase']).correct.mean().unstack().rename(index=METHOD_LABEL)).round(3)
''')
reading('causes')

# ---------------------------------------------------------------- 9 ablations
md(r'''
---
# Part III — Ablation studies

## III.1 Component ablations (approved 2026-12-04)

Each arm changes one component and keeps everything else fixed; its reference is the same method
without the variant on identical episodes (main study for clean, `realistic` study for realistic).
All 24 scenarios, 8 windows × 2 seeds.
''')
code(r'''
ablation = frame[frame.study == 'ablation']
arms = ablation[['method', 'variant']].drop_duplicates().itertuples(index=False)
rows = []
for method, variant in arms:
    for condition, ref_study in (('clean', 'main'), ('realistic', 'realistic')):
        ref = frame[(frame.study == ref_study) & (frame.condition == condition) & (frame.method == method) & (frame.variant == '')]
        arm = ablation[(ablation.condition == condition) & (ablation.method == method) & (ablation.variant == variant)]
        data = pd.concat([ref, arm.assign(method='arm')])
        for metric in ('verified_recovery', 'comfort_dh', 'ev_shortfall_kwh', 'cost', 'gate_rejections'):
            sub = data[data.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else data
            d = paired(sub, method, 'arm', metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(condition=condition, arm=f"{METHOD_LABEL[method]} · {VARIANT_LABEL.get(variant, variant)}",
                                 metric=metric, pairs=len(d), reference=d.reference.mean(), ablated=d.comparison.mean(),
                                 diff=mean, ci_low=low, ci_high=high))
ablation_table = pd.DataFrame(rows)
display(ablation_table.pivot_table(index='arm', columns=['condition', 'metric'], values='diff', sort=False).round(3))
fig, axes = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True)
for ax, metric, title in zip(axes, ('verified_recovery', 'comfort_dh', 'cost'),
                             ('Verified recovery', 'Comfort °C·h', 'Cost')):
    sub = ablation_table[(ablation_table.metric == metric) & (ablation_table.condition == 'realistic')].reset_index(drop=True)
    dot_interval(ax, sub.rename(columns={'diff': 'mean_diff'}), sub['arm'])
    ax.set_title(f'{title}: ablated − reference', loc='left')
fig.text(.01, -.02, 'Realistic condition. Each arm is paired with the same method without the variant.', fontsize=8, color=MUTED)
fig.tight_layout(); save(fig, '11_ablations_realistic'); plt.show()
ablation_table.round(3)
''')
reading('ablations')

# ---------------------------------------------------------------- h3
md(r'''
## III.2 Twin ranking (H3) and Twin synchronisation

Two Twin-related contrasts. The first removes Twin ranking: candidates are taken in policy order. The second keeps the ranking but
runs the Twin open loop, never re-synchronised to measurements (an ablation arm from III.1).
''')
code(r'''
rows = []
for cohort_name, data in (('handover v3', handover), ('onset', onset_cohort)):
    for condition in ('clean', 'realistic'):
        part = data[data.condition == condition]
        for metric in ('verified_recovery', 'comfort_dh', 'cost'):
            sub = part[part.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else part
            d = paired(sub, 'full', 'no_twin_ranking', metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(contrast='no Twin ranking − full', cohort=cohort_name, condition=condition, metric=metric,
                                 pairs=len(d), diff=mean, ci_low=low, ci_high=high))
unsync = ablation_table[ablation_table.arm.str.contains('open-loop')]
for _, r in unsync.iterrows():
    if r.metric in ('verified_recovery', 'comfort_dh', 'cost'):
        rows.append(dict(contrast='open-loop Twin − synchronised', cohort='onset', condition=r.condition, metric=r.metric,
                         pairs=r.pairs, diff=r['diff'], ci_low=r.ci_low, ci_high=r.ci_high))
h3_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(9, 3.8))
sub = h3_table[h3_table.metric == 'verified_recovery'].reset_index(drop=True)
dot_interval(ax, sub.rename(columns={'diff': 'mean_diff'}), [f'{c} · {k} · {d}' for c, k, d in zip(sub.contrast, sub.cohort, sub.condition)])
ax.set_xlabel('difference in verified recovery'); ax.set_title('Twin ranking (H3) vs Twin synchronisation', loc='left')
fig.tight_layout(); save(fig, '11a_twin'); plt.show()
h3_table.round(3)
''')
reading('h3')

# ---------------------------------------------------------------- 11 H4
md(r'''
## III.3 Active probing versus passive diagnosis (H4, P8.4)

Active = `probe_policy_v2` (L3). The probe-eligible cohort is defined from the passive (full) run only:
at least one post-onset hour in which passive diagnosis abstains, is confounded or answers unknown.
''')
code(r'''
rows = []
for condition, ref_study in (('clean', 'main'), ('noise_high', 'robustness')):
    passive = frame[(frame.study == ref_study) & (frame.condition == condition) & (frame.method == 'full')]
    active = frame[(frame.study == 'h4') & (frame.condition == condition)].assign(method='active')
    scen = set(active.scenario)
    data = pd.concat([passive[passive.scenario.isin(scen)], active])
    eligible = set(passive[passive.passive_gap == 1][['window', 'seed', 'scenario']].itertuples(index=False, name=None))
    for cohort_name, sub in (('all episodes', data),
                             ('probe-eligible', data[[k in eligible for k in zip(data.window, data.seed, data.scenario)]])):
        for metric in ('verified_recovery', 'comfort_dh', 'cost'):
            s = sub[sub.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else sub
            d = paired(s, 'full', 'active', metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(condition=condition, cohort=cohort_name, metric=metric, pairs=len(d),
                                 diff=mean, ci_low=low, ci_high=high))
    probed = active.probes_used.fillna(0)
    print(f"{condition}: active runs with ≥1 probe {int((probed > 0).sum())} of {len(active)}; "
          f"probe-eligible episodes {len(eligible)} of {len(passive)}")
h4_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(9, 3.4))
sub = h4_table[h4_table.metric.isin(['verified_recovery', 'comfort_dh'])].reset_index(drop=True)
dot_interval(ax, sub.rename(columns={'diff': 'mean_diff'}),
             [f'{c} · {k} · {m}' for c, k, m in zip(sub.condition, sub.cohort, sub.metric)])
ax.set_xlabel('active − passive'); ax.set_title('H4: active probing − passive diagnosis', loc='left')
fig.tight_layout(); save(fig, '11b_h4'); plt.show()
h4_table.round(3)
''')
reading('h4')

# ---------------------------------------------------------------- sensor aware
md(r'''
## III.4 Sensor-aware SCM calibration (fix for the noise weakness)

The SCM's detection thresholds were re-selected on calibration windows for each sensor-noise model (`scm_policy_noise_low/high.json`) and compared with the noise-free calibration on identical episodes.
''')
code(r'''
aware_map = {'noise_low': 'noise_low_aware', 'noise_high': 'noise_high_aware'}
sa = frame[frame.study.isin(['robustness', 'sensor_aware']) & frame.method.isin(['full', 'full_robust'])
           & frame.condition.isin(list(aware_map) + list(aware_map.values()))]
rows = []
for base, aware in aware_map.items():
    for method in ('full', 'full_robust'):
        for policy, condition in (('noise-free calibration', base), ('sensor-aware calibration', aware)):
            sub = sa[(sa.condition == condition) & (sa.method == method)]
            rec = sub[sub.cohort == 'reactive, recoverable']
            rows.append(dict(sensor_model=base, method=METHOD_LABEL[method], scm_policy=policy,
                             verified_recovery=rec.verified_recovery.mean(), recoverable=len(rec),
                             comfort_dh=sub.comfort_dh.mean(), cost=sub.cost.mean()))
print('Sensor-aware SCM disposition (re-selected on calibration windows per sensor model):')
sa_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(9, 3.4))
labels = [f'{m} · {n.replace("noise_", "")} noise' for m, n in sa_table[['method', 'sensor_model']].drop_duplicates().itertuples(index=False)]
x = np.arange(len(labels))
for offset, policy, color in ((-.2, 'noise-free calibration', SLATE), (.2, 'sensor-aware calibration', BLUE)):
    v = sa_table[sa_table.scm_policy == policy].verified_recovery.to_numpy()
    ax.bar(x + offset, v, width=.38, color=color, label=policy)
    for xi, vi in zip(x + offset, v):
        ax.text(xi, vi + .01, f'{vi:.2f}', ha='center', fontsize=7)
ax.set_xticks(x, labels, fontsize=8); ax.set_ylim(0, 1.1); ax.set_ylabel('verified recovery'); ax.legend(fontsize=8, loc='lower right')
ax.set_title('Sensor-aware vs noise-free SCM calibration', loc='left'); ax.grid(axis='x', visible=False)
fig.tight_layout(); save(fig, '12b_sensor_aware'); plt.show()
sa_table.round(3)
''')
reading('sensor_aware')

# ---------------------------------------------------------------- 16 timing, tariff, HS1, season, seeds
md(r'''
## III.5 Sensitivity: fault timing and tariff look-ahead

Fault onset at 16, 20 or 24 h (catalogue faults, seed 2022); the tariff study reruns the same episodes with a one-hour planner instead of the tariff look-ahead.
''')
code(r'''
onset = frame[frame.study.isin(['main', 'onset']) & frame.method.isin(['full', 'diagnosis_free'])
              & frame.scenario.isin(set(frame[frame.study == 'onset'].scenario)) & (frame.seed == 2022)]
rows = []
for value in sorted(onset.onset_step.unique()):
    d = paired(onset[onset.onset_step == value], 'full', 'diagnosis_free', 'comfort_dh')
    mean, low, high = cluster_bootstrap(d)
    rows.append(dict(onset_hour=value, pairs=len(d), diagnosis_free_minus_full_comfort=mean, ci_low=low, ci_high=high))
print('Fault-timing sensitivity (catalogue faults, seed 2022):'); display(pd.DataFrame(rows).round(3))
tariff = frame[frame.study == 'tariff']
ref = frame[(frame.study == 'main') & (frame.seed == 2022) & frame.method.isin(set(tariff.method))
            & frame.scenario.isin(set(tariff.scenario))]
t = pd.concat([tariff.assign(planner='one-hour planner'), ref.assign(planner='tariff look-ahead')])
print('Tariff look-ahead vs one-hour planner (same episodes):')
display(t.groupby(['method', 'planner'])[['cost', 'cost_raw', 'peak_import_kwh', 'comfort_dh', 'ev_deadline_met']].mean()
        .rename(index=METHOD_LABEL, level=0).round(3))
''')
reading('timing_onset')

md(r'''
## III.6 Conditional multi-step plans (H-S1), season and seed replication
''')
code(r'''
hs1_scen = frame[frame.study == 'hs1'][['scenario', 'condition']].drop_duplicates()
reference_full = frame[(frame.method == 'full') & frame.study.isin(['main', 'robustness'])]
hs1 = pd.concat([frame[frame.study == 'hs1'], reference_full]).merge(hs1_scen, on=['scenario', 'condition'])
rows = []
for condition in ('clean', 'noise_high'):
    part = hs1[hs1.condition == condition]
    rec = part[part.cohort == 'reactive, recoverable']
    for reference, comparison, label in (('full', 'full_lookahead', 'look-ahead vs 1-h (single action)'),
                                         ('full_lookahead', 'full_conditional', 'H-S1: conditional vs single action'),
                                         ('full', 'full_conditional', 'conditional vs 1-h full')):
        for metric, data in (('verified_recovery', rec), ('comfort_dh', part), ('cost', part)):
            d = paired(data, reference, comparison, metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(condition=condition, contrast=label, metric=metric, pairs=len(d), diff=mean,
                                 ci_low=low, ci_high=high))
hs1_contrasts = rows
print('H-S1 (supplementary):'); display(pd.DataFrame(rows).round(3))
print('Why committed plans stopped:', extras['plan_stops'])
reactive_main = compared[(compared.study == 'main') & (compared.cohort == 'reactive, recoverable')]
rows = []
for season_name in ('winter', 'spring', 'summer', 'autumn'):
    sub = reactive_main[reactive_main.season == season_name]
    for comparison in ('diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'dbn_diagnosis'):
        d = paired(sub, 'full', comparison, 'comfort_dh')
        if len(d):
            rows.append(dict(season=season_name, comparison=METHOD_LABEL[comparison], diff=d['diff'].mean(), pairs=len(d)))
print('Comfort difference (method − full) by season, recoverable clean episodes:')
display(pd.DataFrame(rows).pivot_table(index='comparison', columns='season', values='diff')[['winter', 'spring', 'summer', 'autumn']].round(3))
noisy = frame[(frame.study == 'robustness') & (frame.condition == 'noise_high')]
rows = []
for s in (2022, 2023):
    d = paired(noisy[noisy.seed == s], 'full', 'diagnosis_free', 'comfort_dh')
    mean, low, high = cluster_bootstrap(d)
    rows.append(dict(seed=s, contrast='diagnosis-free − full, comfort, high noise', pairs=len(d), diff=mean, ci_low=low, ci_high=high))
pd.DataFrame(rows).round(3)
''')
reading('timing')

# ---------------------------------------------------------------- 12 robustness
md(r'''
---
# Part IV — Comparisons

## IV.1 Robustness: sensor noise, Twin mismatch and plant–Twin thermal mismatch (P8.9)

Robustness study, 16 scenarios, 8 windows × 2 seeds; clean references from the main study.
Recoverability is re-labelled by the oracle under each condition. Scoring always uses true meters.
''')
code(r'''
CONDITIONS = ['clean', 'noise_low', 'noise_high', 'twin_mismatch', 'thermal_mismatch_plant', 'realistic']
robust = pd.concat([frame[frame.study == 'robustness'],
                    frame[(frame.study == 'main') & frame.scenario.isin(set(frame[frame.study == 'robustness'].scenario))]])
robust = robust[robust.method.isin(set(frame[frame.study == 'robustness'].method)) & (robust.method != 'oracle_witness')]
conds = [c for c in CONDITIONS if c in set(robust.condition)]
comfort = robust.pivot_table(index='method', columns='condition', values='comfort_dh', aggfunc='mean')[conds]
recovery = robust[robust.cohort == 'reactive, recoverable'].pivot_table(index='method', columns='condition',
                                                                        values='verified_recovery', aggfunc='mean')[conds]
order = [m for m in METHOD_ORDER if m in comfort.index]
comfort, recovery = comfort.reindex(order), recovery.reindex(order)
fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.2))
x = np.arange(len(conds))
styles = [('full', BLUE), ('full_robust', ORANGE), ('diagnosis_free', AQUA), ('adaptive_model', PURPLE),
          ('bayesian_diagnosis', YELLOW), ('dbn_diagnosis', SLATE)]
for ax, data, title, ylabel in ((axes[0], comfort, 'Comfort violation', '°C·h per episode'),
                                (axes[1], recovery, 'Verified recovery', 'share of recoverable episodes')):
    for method, color in styles:
        if method in data.index:
            ax.plot(x, data.loc[method, conds], marker='o', color=color, linewidth=2, label=METHOD_LABEL[method])
    ax.set_xticks(x, [CONDITION_LABEL[c] for c in conds], rotation=20, ha='right')
    ax.set_title(f'{title} under degraded sensing and models', loc='left'); ax.set_ylabel(ylabel)
axes[1].legend(fontsize=8, loc='lower left')
fig.tight_layout(); save(fig, '12_robustness'); plt.show()
comfort.index, recovery.index = label_methods(comfort.index), label_methods(recovery.index)
print('Mean comfort violation (°C·h):'); display(comfort.round(2))
print('Verified recovery (recoverable episodes):'); display(recovery.round(3))
rd = diag[diag.study.isin(['main', 'robustness']) & diag.method.isin(['full', 'bayesian_diagnosis', 'dbn_diagnosis'])
          & (diag.variant == '') & (diag.building == REFERENCE)]
rd_summary = rd.groupby(['method', 'condition']).apply(lambda d: pd.Series(dict(
    coverage=d[d.representable].emitted.mean(), accuracy_when_emitted=d[d.representable & d.emitted].correct.mean(),
    unknown_share=(d.status == 'unknown').mean(), false_alarm=d[d.scenario == 'healthy'].false_alarm.mean())))
rd_summary.rename(index=METHOD_LABEL, level=0).round(3)
''')
reading('robustness')

# ---------------------------------------------------------------- 13 adaptive / H2c
md(r'''
## IV.2 Adaptive-model baseline (H2c)

Same episodes; comparators from the main (clean) and robustness studies.
''')
code(r'''
rows = []
for condition, ref_study in (('clean', 'main'), ('noise_low', 'robustness'), ('noise_high', 'robustness'),
                             ('twin_mismatch', 'robustness'), ('thermal_mismatch_plant', 'robustness'), ('realistic', 'realistic')):
    ref = frame[(frame.study == ref_study) & (frame.condition == condition) & frame.method.isin(['full', 'diagnosis_free'])]
    ada = frame[(frame.condition == condition) & (frame.method == 'adaptive_model')
                & frame.study.isin(['adaptive', 'robustness', 'realistic'] if condition != 'clean' else ['adaptive'])]
    data = pd.concat([ref, ada])
    for comparison in ('adaptive_model', 'diagnosis_free'):
        for metric in ('verified_recovery', 'comfort_dh', 'cost'):
            sub = data[data.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else data
            d = paired(sub, 'full', comparison, metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(condition=condition, comparison=METHOD_LABEL[comparison], metric=metric, pairs=len(d),
                                 diff=mean, ci_low=low, ci_high=high))
adaptive_table = pd.DataFrame(rows)
display(adaptive_table.pivot_table(index=['comparison', 'metric'], columns='condition', values='diff', sort=False)
        [[c for c in CONDITIONS if c in set(adaptive_table.condition)]].round(3))
clean = pd.concat([frame[(frame.study == 'main') & (frame.method == 'full')],
                   frame[(frame.study == 'adaptive') & (frame.condition == 'clean')]])
by_scenario = clean.groupby(['scenario', 'method']).comfort_dh.mean().unstack()
by_scenario['adaptive − full'] = by_scenario['adaptive_model'] - by_scenario['full']
by_scenario.sort_values('adaptive − full').round(2)
''')
reading('adaptive')

# ---------------------------------------------------------------- 14 paper baselines
md(r'''
## IV.3 Literature baselines: El Makroum et al. and LA-UPAHEM (adapted)

Each runs only on the scenarios its paper covers (El Makroum: EV; LA-UPAHEM: thermal comfort and the
preference update). Comparators come from the same episodes (main for the reference house, houses
study for the other nine houses, `realistic` for the realistic condition on the reference house).

*Audit fix (2026-12-05, commit c920cdf):* in the first execution, LA-UPAHEM's storage requests near a full or
empty battery could not be predicted by the Twin, and the physical gate then held the **whole** command
(heating and EV included) in about half of its controlled hours. The adapter now drops only the saturating
storage part, as the paper's environment clips it, and all 1,920 LA-UPAHEM runs were re-executed. The
pre-fix runs are kept in `outputs/campaign/campaign_v3_la_upahem_pre_fix_20261205/`.
''')
code(r'''
paper = frame[frame.study == 'paper_baselines']
rows = []
for method in ('el_makroum', 'la_upahem'):
    scen = set(paper[paper.method == method].scenario)
    for condition in ('clean', 'realistic'):
        own = paper[(paper.method == method) & (paper.condition == condition)]
        ref_studies = ['main', 'houses'] if condition == 'clean' else ['realistic']
        refs = frame[frame.study.isin(ref_studies) & (frame.condition == condition) & frame.scenario.isin(scen)
                     & frame.method.isin(['full', 'diagnosis_free', 'rule_based'])]
        data = pd.concat([refs, own])
        for comparison in ('full', 'diagnosis_free', 'rule_based'):
            for metric in ('comfort_dh', 'ev_shortfall_kwh', 'cost', 'verified_recovery'):
                sub = data[data.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else data
                d = paired(sub, comparison, method, metric)
                if len(d):
                    mean, low, high = cluster_bootstrap(d)
                    rows.append(dict(baseline=METHOD_LABEL[method], condition=condition, vs=METHOD_LABEL[comparison],
                                     metric=metric, houses=d.building.nunique(), pairs=len(d),
                                     comparator=d.reference.mean(), baseline_value=d.comparison.mean(),
                                     diff=mean, ci_low=low, ci_high=high))
paper_table = pd.DataFrame(rows)
print('Physical-gate holds per run (18 controlled hours):',
      paper.groupby(['method', 'condition'])['gate_blocked_physical'].mean().round(2).to_dict())
display(paper_table.pivot_table(index=['baseline', 'condition', 'vs'], columns='metric', values='diff').round(3))
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.6))
for ax, (method, metric, unit) in zip(axes, (('la_upahem', 'comfort_dh', '°C·h'), ('el_makroum', 'ev_shortfall_kwh', 'kWh'))):
    sub = paper_table[(paper_table.baseline == METHOD_LABEL[method]) & (paper_table.metric == metric)
                      & (paper_table.condition == 'clean')].reset_index(drop=True)
    dot_interval(ax, sub.rename(columns={'diff': 'mean_diff'}), [f'{METHOD_LABEL[method]} − {v}' for v in sub.vs])
    ax.set_title(f'{METHOD_LABEL[method]}: {metric} ({unit}), clean, 10 houses', loc='left')
    ax.set_xlabel('negative = paper baseline better')
fig.tight_layout(); save(fig, '13_paper_baselines'); plt.show()
paper_table.round(3)
''')
reading('paper')

# ---------------------------------------------------------------- 15 houses
md(r'''
## IV.4 Multi-building generalisation (10 development houses, 3 climates)

Main design on the nine additional development houses (`houses` study) plus the reference house
(`main`). Per-house calibration. Inference: two-stage bootstrap (houses, then windows); climate is
reported as a factor. The three held-out test houses were not run here; they appear only in Part VII.
''')
code(r'''
houses = pd.concat([frame[frame.study == 'houses'], frame[frame.study == 'main']])
climates = houses.drop_duplicates('building').set_index('building')['climate']
rec = houses[houses.cohort == 'reactive, recoverable']
per_house = rec.pivot_table(index='building', columns='method', values='verified_recovery', aggfunc='mean')
per_house = per_house[[m for m in METHOD_ORDER if m in per_house.columns]]
per_house.insert(0, 'climate', climates.reindex(per_house.index))
per_house.index = [b[-6:] for b in per_house.index]
display(per_house.sort_values('climate').round(3))
rows = []
for scope, data in [('all 10 houses', houses)] + [(c, houses[houses.climate == c]) for c in sorted(set(climates))]:
    r = data[data.cohort == 'reactive, recoverable']
    for comparison in ('diagnosis_free', 'rule_diagnosis', 'bayesian_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
                       'agentic_fdd_diagnosis', 'no_twin_ranking', 'adaptive_model', 'rule_based'):
        for metric, sub in (('verified_recovery', r), ('comfort_dh', data)):
            d = paired(sub, 'full', comparison, metric)
            if len(d):
                mean, low, high = cluster_bootstrap(d)
                rows.append(dict(scope=scope, comparison=METHOD_LABEL[comparison], metric=metric,
                                 houses=d.building.nunique(), pairs=len(d), diff=mean, ci_low=low, ci_high=high))
houses_table = pd.DataFrame(rows)
sub = houses_table[(houses_table.metric == 'verified_recovery') & (houses_table.comparison == 'Diagnosis-free')].reset_index(drop=True)
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.6))
dot_interval(axes[0], sub.rename(columns={'diff': 'mean_diff'}), [f'{s} ({h} houses)' for s, h in zip(sub.scope, sub.houses)])
axes[0].set_title('H1 by climate: diagnosis-free − full, verified recovery', loc='left')
house_h1 = []
for building, part in rec.groupby('building'):
    d = paired(part, 'full', 'diagnosis_free', 'verified_recovery')
    if len(d):
        mean, low, high = cluster_bootstrap(d)
        house_h1.append(dict(house=building[-6:], climate=climates.get(building), mean_diff=mean, ci_low=low, ci_high=high))
house_h1 = pd.DataFrame(house_h1).sort_values(['climate', 'house']).reset_index(drop=True)
dot_interval(axes[1], house_h1, [f'{h} · {c}' for h, c in zip(house_h1.house, house_h1.climate)], color=SLATE)
axes[1].set_title('H1 per house (window-cluster CI)', loc='left')
fig.tight_layout(); save(fig, '14_houses_h1'); plt.show()
houses_table.pivot_table(index=['comparison', 'metric'], columns='scope', values='diff', sort=False).round(3)
''')
reading('houses')

# ---------------------------------------------------------------- 19 live
md(r'''
---
# Part V — Live LLM studies

## V.1 Live pilots: scripted stand-in versus live models

The campaign uses a **scripted** stand-in for the LLM at decision points D1 (route), D2 (diagnosis
check) and D5 (candidate choice). Live models were called through the GapGPT gateway on development
windows. Each **pilot** pairs one episode run with the scripted model and the same episode run with a live
model. The **repeat** receipts (`_rep1..3`) run 2 pilot episodes three times under the current prompt.
Receipts affected by the quota exhaustion of 2026-12-05 were quarantined in
`reports/setup/live_quota_exhausted_20261205/` and are not used.
''')
code(r'''
rows = []
for path in sorted((ROOT / 'reports/setup').glob('live_pilot_*.json')):
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if 'pairs' not in receipt:
        continue
    for pair in receipt['pairs']:
        live, scripted = pair.get('live') or {}, pair.get('scripted') or {}
        lm, sm = live.get('metrics') or {}, scripted.get('metrics') or {}
        rows.append(dict(model=receipt['model'], receipt=path.stem.replace('live_pilot_', ''), scenario=pair['scenario'],
                         window=pair['start'], live_status=live.get('status'),
                         comfort_live=lm.get('comfort_degree_hours'), comfort_scripted=sm.get('comfort_degree_hours'),
                         cost_live=lm.get('energy_cost_terminal_adjusted'), cost_scripted=sm.get('energy_cost_terminal_adjusted'),
                         fallback_live=live.get('fallback_intervals'), calls=live.get('model_events'),
                         input_tokens=live.get('input_tokens'), output_tokens=live.get('output_tokens')))
live = pd.DataFrame(rows)
live_summary = live.groupby('receipt').agg(model=('model', 'first'), pairs=('scenario', 'size'),
                                           completed=('live_status', lambda s: int((s == 'completed').sum())),
                                           comfort_live=('comfort_live', 'mean'), comfort_scripted=('comfort_scripted', 'mean'),
                                           cost_live=('cost_live', 'mean'), cost_scripted=('cost_scripted', 'mean'),
                                           fallback_hours=('fallback_live', 'sum'), calls=('calls', 'sum'),
                                           input_tokens=('input_tokens', 'sum'), output_tokens=('output_tokens', 'sum'))
connectivity = read('reports/setup/model_connectivity.json')
print('Connectivity on', connectivity['recorded_at_utc'], {m['model']: m.get('usable_protocol') or 'NOT USABLE'
                                                           for m in connectivity['models']})
live_summary.round(3)
''')
reading('live_pilots')

md(r'''
## V.2 Repeatability across six live models

`reports/setup/live_models_summary.json` (written by `scripts/simulation/summarize_live.py`, no API calls) summarises every
receipt per model and prompt version. *Repeat consistency* = share of decision hours on which the repeats of
the same episode chose the same action. *Twin agreement* = share of live choices equal to the Twin's top
candidate. *provider unavailable* = calls the gateway did not answer (the workflow falls back safely).
''')
code(r'''
summary = read('reports/setup/live_models_summary.json')
rows = []
for key, v in summary.items():
    if '[' in key or v.get('repeat_consistency') is None:
        continue  # older prompt versions are reported in the pilot receipts only
    rows.append(dict(model=key, episodes=v['episodes'], repeated_episodes=v['repeated_episodes'], calls=v['calls'],
                     repeat_consistency=v['repeat_consistency'], twin_agreement=v['agreement'], chosen=v['chosen'],
                     abstained=v['abstained'], invalid=v['invalid'], provider_unavailable=v['provider_unavailable'],
                     comfort_diff_vs_scripted=v['mean_comfort_diff'], cost_diff_vs_scripted=v['mean_cost_diff'],
                     violations=v['violations'], gate_fallbacks=v['gate_fallbacks'],
                     tokens_per_episode=v['tokens_per_episode'], latency_median_s=v['latency_median_s']))
repeatability = pd.DataFrame(rows).sort_values('repeat_consistency', ascending=False).set_index('model')
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.4), sharey=True)
y = np.arange(len(repeatability))
axes[0].barh(y - .2, repeatability.repeat_consistency, height=.38, color=BLUE, label='repeat consistency')
axes[0].barh(y + .2, repeatability.twin_agreement, height=.38, color=AQUA, label='agreement with Twin top choice')
axes[0].set_xlim(0, 1.05); axes[0].legend(fontsize=8, loc='lower left'); axes[0].set_title('Decision stability', loc='left')
axes[1].barh(y, repeatability.provider_unavailable * 100, height=.5, color=ORANGE)
for yi, v in zip(y, repeatability.provider_unavailable * 100):
    axes[1].text(v, yi, f' {v:.1f}%', va='center', fontsize=8)
axes[1].set_title('Calls not answered by the provider, %', loc='left')
for ax in axes:
    ax.set_yticks(y, repeatability.index); ax.grid(axis='y', visible=False)
axes[0].invert_yaxis()
fig.tight_layout(); save(fig, '17b_live_repeatability'); plt.show()
repeatability.round(3)
''')
reading('live_repeat')

md(r'''
## V.3 Live replication of H1 (gpt-6-luna)

The same live model drives both arms (full workflow and diagnosis-free) on all 40 clean handover-cohort-v3
episodes of the reference house (80 runs). Runs are scored with the campaign's P8.12 scorer
(`scripts/simulation/summarize_live_h1.py`). The scripted runs of the same episodes are shown alongside.
''')
code(r'''
# Live-LLM replication of H1 (same live model in both arms; handover cohort v3, reference house, clean).
# Scored with the campaign's P8.12 scorer by scripts/simulation/summarize_live_h1.py.
live_h1_files = sorted(DATA.glob('live_h1_*.csv'))
if not live_h1_files:
    print('No live H1 tables yet (reports/experiments/live_h1_*.csv).')
for path in live_h1_files:
    lh = pd.read_csv(path)
    lh['window'] = 'development:' + lh['start'].astype(str)
    model = lh['model'].iloc[0]
    print(f"{path.name}: {lh['model'].iloc[0]}, {lh[['start', 'seed', 'scenario']].drop_duplicates().shape[0]} episodes, "
          f"{len(lh)} runs, {int((lh.status != 'completed').sum())} not completed, {int(lh['model_events'].fillna(0).sum())} model events")
    rows = []
    for metric, cohort in (('restored', 'reactive, recoverable'), ('comfort_dh', None), ('cost', None)):
        part = lh if cohort is None else lh[lh.cohort == cohort]
        d = paired(part, 'diagnosis_free', 'full', metric, keys=('building', 'window', 'seed', 'scenario'))
        mean, low, high = cluster_bootstrap(d)
        rows.append(dict(contrast='live: full − diagnosis-free', metric=metric, pairs=len(d), mean_diff=mean,
                         ci_low=low, ci_high=high, better=int((d['diff'] > 1e-9).sum()), worse=int((d['diff'] < -1e-9).sum())))
        s = lh.assign(**{metric: lh[f'scripted_{metric}']})
        s = s if cohort is None else s[s.cohort == cohort]
        d = paired(s, 'diagnosis_free', 'full', metric, keys=('building', 'window', 'seed', 'scenario'))
        mean, low, high = cluster_bootstrap(d)
        rows.append(dict(contrast='scripted, same episodes', metric=metric, pairs=len(d), mean_diff=mean,
                         ci_low=low, ci_high=high, better=int((d['diff'] > 1e-9).sum()), worse=int((d['diff'] < -1e-9).sum())))
    live_h1_table = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 2.8))
    for ax, metric, title in zip(axes, ('restored', 'comfort_dh', 'cost'), ('Verified recovery', 'Comfort °C·h', 'Cost')):
        sub = live_h1_table[live_h1_table.metric == metric].reset_index(drop=True)
        dot_interval(ax, sub, ['live model', 'scripted, same episodes'])
        ax.set_title(f'{title}: full − diagnosis-free', loc='left')
    fig.tight_layout(); save(fig, '17c_live_h1'); plt.show()
    display(live_h1_table.round(3))
    agree = lh.dropna(subset=['restored', 'scripted_restored'])
    print('Live vs scripted, same episode and arm: verified recovery agrees in',
          f"{(agree['restored'] == agree['scripted_restored']).mean():.1%} of {len(agree)} runs; mean comfort live − scripted",
          f"{(lh['comfort_dh'] - lh['scripted_comfort_dh']).mean():+.3f} °C·h")
''')
reading('live_h1')

# ---------------------------------------------------------------- 17 gate
md(r'''
---
# Part VI — Safety, regret and computational cost

## VI.1 Safety-gate outcomes by category

Per controlled hour, from the runtime's gate tags (2026-12-04 fix): rejected selection, blocked
physical, blocked service, flagged service (dispatched unchanged as best effort), planner infeasible,
model fallback and injected scenario faults. Reference house, onset cohort; the adapted literature
controllers on their own scenarios (same house).
''')
code(r'''
gate_cols = [c for c in frame.columns if c.startswith('gate_') and c != 'gate_rejections']
g = pd.concat([compared[compared.study.isin(['main', 'realistic', 'adaptive']) & compared.method.isin(METHOD_ORDER)],
               compared[(compared.study == 'paper_baselines') & (compared.building == REFERENCE)]])
gate_table = g.groupby(['condition', 'method'])[gate_cols].sum()
gate_table = (100 * gate_table.div(g.groupby(['condition', 'method']).size() * 18, axis=0))
gate_table.columns = [c.replace('gate_', '') for c in gate_table.columns]
gate_table = gate_table.rename(index=METHOD_LABEL, level=1)
print('Gate outcomes per 100 controlled hours:')
realistic_gate = gate_table.xs('realistic', level=0)
realistic_gate = realistic_gate.loc[:, realistic_gate.sum() > 0]
fig, ax = plt.subplots(figsize=(10, 4.6))
left = np.zeros(len(realistic_gate))
for column, color in zip(realistic_gate.columns, (BLUE, ORANGE, AQUA, YELLOW, PURPLE, SLATE, '#b0b0b0')):
    ax.barh(realistic_gate.index, realistic_gate[column], left=left, color=color, label=column.replace('_', ' '), height=.6)
    left += realistic_gate[column].to_numpy()
ax.invert_yaxis(); ax.grid(axis='y', visible=False); ax.legend(fontsize=7, loc='lower right')
ax.set_xlabel('gate events per 100 controlled hours'); ax.set_title('Safety-gate outcomes, realistic condition', loc='left')
fig.tight_layout(); save(fig, '15b_gate'); plt.show()
gate_table.round(2)
''')
reading('gate')

# ---------------------------------------------------------------- 18 replay
md(r'''
## VI.2 Counterfactual regret replay on the plant (P8.14)

Every candidate the planner offered at each post-onset hour is replayed from the common state with
the method's own recorded actions as the frozen continuation (3 h). The omission branch repeats the
previous command; a changed command is *avoidable* when the omission still meets every requirement.
''')
code(r'''
path = DATA / 'counterfactual_replay.json'
replay = json.loads(path.read_text())
print(json.dumps({k: v for k, v in replay['summary'].items() if k != 'scope'}, indent=1)[:1500])
per = pd.DataFrame([dict(scenario=e['scenario'], zero_regret=h.get('regret', 0) <= 1e-9, avoidable=h.get('avoidable'))
                    for e in replay['episodes'] for h in e['hours']])
replay_table = per.groupby('scenario').agg(decision_hours=('zero_regret', 'size'), zero_regret_share=('zero_regret', 'mean'),
                            avoidable_change_share=('avoidable', lambda s: s.dropna().astype(float).mean()))
replay_table = replay_table.sort_values('zero_regret_share')
fig, ax = plt.subplots(figsize=(10, max(3, .28 * len(replay_table))))
y = np.arange(len(replay_table))
ax.barh(y - .2, replay_table.zero_regret_share, height=.38, color=BLUE, label='zero-regret decisions')
ax.barh(y + .2, replay_table.avoidable_change_share.fillna(0), height=.38, color=ORANGE, label='avoidable command changes')
ax.set_yticks(y, replay_table.index, fontsize=8); ax.set_xlim(0, 1.05); ax.grid(axis='y', visible=False); ax.legend(fontsize=8, loc='lower right')
ax.set_xlabel('share of assessable decision hours'); ax.set_title('Counterfactual replay (3-h horizon) by scenario', loc='left')
fig.tight_layout(); save(fig, '16b_replay'); plt.show()
replay_table.round(3)
''')
reading('replay')

# ---------------------------------------------------------------- 20 overhead
md(r'''
## VI.3 Computational overhead (scripted model)
''')
code(r'''
overhead = compared.groupby('method').agg(decision_ms=('decision_ms', 'mean'), episode_seconds=('wall_seconds', 'mean'))
overhead = overhead.reindex([m for m in METHOD_ORDER + ['el_makroum', 'la_upahem', 'full_lookahead', 'full_conditional']
                             if m in overhead.index])
fig, ax = plt.subplots(figsize=(8, 4.6))
y = np.arange(len(overhead))
ax.barh(y, overhead['decision_ms'], color=BLUE, height=.6)
for yi, v in zip(y, overhead['decision_ms']):
    ax.text(v, yi, f' {v:.0f} ms', va='center', fontsize=8)
ax.set_yticks(y, label_methods(overhead.index)); ax.invert_yaxis(); ax.grid(axis='y', visible=False)
ax.set_xlabel('mean wall time per controlled hour, ms (14 parallel workers)')
ax.set_title('Computational overhead per decision', loc='left')
fig.tight_layout(); save(fig, '15_overhead'); plt.show()
overhead.index = label_methods(overhead.index)
overhead.round(1)
''')
reading('20_1')

# ---------------------------------------------------------------- held-out
exec((HERE / 'part_heldout.py').read_text(encoding='utf-8'))
# ---------------------------------------------------------------- verdict
md(r'''
---
# Part VIII — Synthesis

## VIII.1 Hypothesis verdicts (development and held-out evidence)

The table collects the estimates computed above. A development hypothesis is marked *supported (development)*
only when its 95% interval excludes zero in the hypothesis direction, and, for the secondary family, when
the Holm-adjusted p-value is below 0.05. The held-out rows (Part VII) use the frozen decision rules:
one-sided p < 0.05 for H1 and the onset co-primary, Holm-adjusted p < 0.05 for H2a–H4. The verdict column is filled in from those numbers. The reading
underneath adds the context that the numbers alone do not carry.
''')
code(r'''
def verdict(low, high, p=None, sign=1):
    lo, hi = sorted((sign * low, sign * high))
    if lo > 0 and (p is None or p < .05):
        return 'supported (development)'
    if hi < 0:
        return 'reversed'
    if sign * (low + high) / 2 < 0:
        return 'not supported (opposite direction)'
    return 'not supported'

rows = []
for _, r in family.iterrows():
    p = None if r.hypothesis == 'H1' else r.p_holm
    rows.append(dict(hypothesis=r.hypothesis, evidence=f'{r.contrast}, realistic handover cohort v3', estimate=r.estimate,
                     ci_low=r.ci_low, ci_high=r.ci_high, p=r.p_one_sided if p is None else p,
                     verdict=verdict(r.ci_low, r.ci_high, p)))
h1_onset = onset_contrasts['realistic']
h1_onset = h1_onset[(h1_onset.comparison == 'Diagnosis-free') & (h1_onset.metric == 'verified_recovery')].iloc[0]
rows.append(dict(hypothesis='H1 (onset cohort)', evidence='full − diagnosis-free, realistic onset cohort',
                 estimate=-h1_onset.mean_diff, ci_low=-h1_onset.ci_high, ci_high=-h1_onset.ci_low, p=np.nan,
                 verdict=verdict(-h1_onset.ci_high, -h1_onset.ci_low)))
h1_houses = handover_houses[(handover_houses.condition == 'realistic') & (handover_houses.comparison == 'Diagnosis-free')].iloc[0]
rows.append(dict(hypothesis='H1 (10 houses)', evidence='full − diagnosis-free, realistic handover, two-stage bootstrap',
                 estimate=-h1_houses['diff'], ci_low=-h1_houses.ci_high, ci_high=-h1_houses.ci_low, p=np.nan,
                 verdict=verdict(-h1_houses.ci_high, -h1_houses.ci_low)))
for _, r in live_h1_table[live_h1_table.metric == 'restored'].iterrows():
    rows.append(dict(hypothesis=f'H1 ({r.contrast.split(":")[0]})',
                     evidence=('live gpt-6-luna in both arms' if r.contrast.startswith('live') else 'scripted stand-in')
                     + ', 40 clean handover episodes',
                     estimate=r.mean_diff, ci_low=r.ci_low, ci_high=r.ci_high, p=np.nan, verdict=verdict(r.ci_low, r.ci_high)))
hs1_rows = pd.DataFrame(hs1_contrasts)
r = hs1_rows[(hs1_rows.contrast.str.startswith('H-S1')) & (hs1_rows.metric == 'verified_recovery') & (hs1_rows.condition == 'clean')]
if len(r):
    r = r.iloc[0]
    rows.append(dict(hypothesis='H-S1', evidence='conditional − single action, clean', estimate=r['diff'], ci_low=r.ci_low,
                     ci_high=r.ci_high, p=np.nan, verdict=verdict(r.ci_low, r.ci_high)))
for _, r in heldout_table.iterrows():
    name = {'H1 (primary)': 'H1', 'H1 onset (co-primary)': 'H1 (onset cohort)'}.get(r.hypothesis, r.hypothesis)
    rows.append(dict(hypothesis=f'{name} — HELD-OUT', evidence='held-out test windows, frozen protocol',
                     estimate=r.estimate, ci_low=r.ci_low, ci_high=r.ci_high, p=r.p,
                     verdict='supported (held-out, confirmatory)' if r.supported else 'not supported (held-out)'))
verdicts = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(10, .42 * len(verdicts) + 1))
colors = {'supported (development)': AQUA, 'not supported': SLATE, 'not supported (opposite direction)': YELLOW,
          'reversed': ORANGE, 'supported (held-out, confirmatory)': BLUE, 'not supported (held-out)': '#7a7a7a'}
yy = np.arange(len(verdicts))[::-1]
for yi, (_, r) in zip(yy, verdicts.iterrows()):
    ax.hlines(yi, r.ci_low, r.ci_high, color=colors[r.verdict], linewidth=2.2)
    ax.plot(r.estimate, yi, 'o', color=colors[r.verdict], markeredgecolor='white', markersize=7)
ax.axvline(0, color='#9c9c9c', linewidth=1)
ax.set_yticks(yy, verdicts.hypothesis); ax.grid(axis='y', visible=False)
handles = [plt.Line2D([], [], color=c, marker='o', linewidth=2, label=k) for k, c in colors.items()]
ax.legend(handles=handles, fontsize=8, loc='upper right')
ax.set_xlabel('difference in verified recovery (positive = hypothesis direction)')
ax.set_title('Hypothesis verdicts: development evidence and the held-out confirmatory test', loc='left')
fig.tight_layout(); save(fig, '18_verdicts'); plt.show()
verdicts.round(3)
''')
reading('verdict')

for key in ('findings', 'limitations', 'status'):
    reading(key)

exec((HERE / 'part_followup.py').read_text(encoding='utf-8'))

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata['kernelspec'] = {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}
nb.metadata['language_info'] = {'name': 'python'}
out = ROOT / 'notebooks/HEMS_Final_Results.ipynb'
nbformat.write(nb, out)
print('wrote', out, len(cells), 'cells')
