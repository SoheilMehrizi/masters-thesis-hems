# Appendix: preconditions, held-out run details, reproduction and task register. Exec'd by build_v2.py.
md(r'''
---
# Appendix

* **A. Preconditions.** What had to hold before any comparison could count: contract tests, Twin parity, and the components
  calibrated before the campaign.
* **B. Held-out campaign details.** Run counts, the one disclosed deviation, and the frozen protocol.
* **C. Reproduction and task register.** How to rebuild this notebook, and where each project task (P-codes) is evidenced.
''')

md(r'''
## A.1 Contract tests

The unit-test suite checks the experimental contracts:
* agents cannot see future rows or latent simulator state;
* authority is checked after the LLM's selection;
* EV disconnection and storage saturation fail closed;
* the runtime refuses held-out or invalid assignments;
* the P8.12 scorer reproduces its hand-computed fixtures;
* the handover cohort certifies an identical plant state by digest before every method takes over;
* the D1 routing rules hold.

If any of these failed, a difference between two arms could come from something other than the component that differs between
them. Set `RUN_TESTS = True` to run the whole suite (simulation, tooling and UI) from the notebook; by default the last recorded
result is shown so that the notebook executes quickly.
''')

code(r'''
import subprocess, time
RUN_TESTS = os.environ.get('HEMS_RUN_TESTS', '0') == '1'
python = ROOT / '.venv/Scripts/python.exe'
if RUN_TESTS and python.exists():
    t0, total = time.time(), 0
    for suite in ('tests/simulation', 'tests/tooling', 'tests/ui'):
        proc = subprocess.run([str(python), '-m', 'unittest', 'discover', '-s', suite, '-t', '.'], cwd=ROOT, capture_output=True,
                              text=True, encoding='utf-8', errors='replace')
        log = proc.stdout + proc.stderr
        total += int(re.search(r'Ran (\d+)', log).group(1))
        print(f'{suite}: exit code {proc.returncode};', ' | '.join(l for l in log.splitlines() if re.match(r'^(Ran |OK|FAILED)', l)))
        assert proc.returncode == 0, log[-2000:]
    print(f'{total} tests passed in {time.time() - t0:.0f} s')
else:
    recorded = sorted((ROOT / 'reports/setup').glob('tests_*.txt'))
    if recorded:
        log = recorded[-1].read_text(encoding='utf-8', errors='replace')
        print(f'recorded result ({recorded[-1].relative_to(ROOT).as_posix()}):')
        print('\n'.join(l for l in log.splitlines() if re.match(r'^(Ran |OK|FAILED)', l)))
    else:
        print('No recorded test result found; set HEMS_RUN_TESTS=1 to run the suite.')
modules = sorted(p.stem for p in (ROOT / 'tests').glob('*/test_*.py'))
print(f'{len(modules)} test modules:', ', '.join(m.replace('test_', '') for m in modules))
''')

card('A.2', 'Digital Twin parity',
     question='When nothing is wrong, does the Twin reproduce the plant?',
     why='The Twin ranks candidates and is synchronised from measurements. Any Twin–plant difference in the experiments must come '
         'from a deliberate source (the injected fault, the calibrated thermal mismatch, the device-Twin mismatch condition), never '
         'from an implementation error.',
     setup='One-step replay of the Twin against the plant on nominal (fault-free) windows from the FIT, CALIBRATION and DEVELOPMENT '
           'roles (`reports/setup/recurrent_home_twin_validation.json`). The Twin rebuilds its recurrent thermal memory from authorised '
           'measurements only and never copies the simulator\'s hidden tensors.',
     read='Maximum absolute one-step error per window, log scale; anything below about 1e-5 is numerical round-off.')

code(r'''
chapter('A')
twin = read('reports/setup/recurrent_home_twin_validation.json')
assert twin['held_out_used'] is False
parity = pd.DataFrame(twin['rows']).set_index(['split', 'start'])
fig, ax = plt.subplots(figsize=(10, 2.9))
x = np.arange(len(parity))
for offset, column, color, label in ((-.2, 'replay_max_abs_c', OURS, 'indoor temperature, max |ΔT| (°C)'),
                                     (.2, 'ac_bus_max_abs_kwh', DIAGNOSER, 'AC bus energy, max |ΔE| (kWh)')):
    ax.bar(x + offset, parity[column], width=.38, color=color, label=label)
ax.set_yscale('log'); ax.set_xticks(x, [f'{s}\n{t}' for s, t in parity.index], fontsize=8)
ax.legend(loc='upper left', bbox_to_anchor=(1.01, 1), fontsize=8); ax.grid(axis='x', visible=False)
ax.set_ylabel('max one-step error (log)'); ax.set_title('Twin versus plant one-step parity on nominal windows')
number = save(fig, 'twin_parity'); plt.show()
caption(number, 'One-step Twin–plant parity on nominal windows of each data role.')
parity.map(lambda v: f'{v:.2e}')
''')

outcome(key='The Twin matches the plant to within **3×10⁻⁶ °C** in indoor temperature and **4×10⁻⁷ kWh** on the AC bus: numerical '
            'round-off.',
        interpretation='The Twin is an exact copy of the plant dynamics when nothing is wrong, so every Twin–plant difference in the '
                       'experiments is deliberate.',
        caveats='Parity on nominal windows is not physical validity for a real building; it shows that the Twin is internally '
                'consistent with the simulated plant.')

card('A.3', 'Components calibrated before the campaign',
     question='How were the realistic thermal mismatch and the reference-paper diagnosers set, and what do they learn?',
     why='Both are inputs to the comparisons. They had to be fixed before any development or held-out window was used.',
     setup='FIT and CALIBRATION windows only. (a) The plant–Twin thermal bias of the realistic condition, selected to give a one-hour '
           'Twin RMSE near 0.3 °C (`configs/simulation/plant_mismatch_v1.json`). (b) The parents EECL learned per house '
           '(`reports/setup/reference_diagnosers_fit.json`).',
     read='(a) Twin RMSE against the bias; the dashed line is the target, the grey line the selected bias. (b) How often each signal '
          'was chosen as a parent of a fault node across the ten houses.')

code(r'''
mismatch = read('configs/simulation/plant_mismatch_v1.json')
cand = pd.DataFrame(mismatch['candidates']).T.astype(float)
cand.index = cand.index.astype(float)
fit = read('reports/setup/reference_diagnosers_fit.json')
houses_fit = fit.get('houses', fit)
parents = Counter(p for s in (e['eecl_structure'] for e in houses_fit.values() if isinstance(e, dict) and 'eecl_structure' in e)
                  for v in s.values() for p in v)
fig, axes = plt.subplots(1, 2, figsize=(13, 3.6), gridspec_kw=dict(width_ratios=[1, 1.3], wspace=0.55))
ax = axes[0]
ax.plot(cand.index, cand.rmse_c, 'o-', color=DIAGNOSER, linewidth=2)
ax.axhline(mismatch['target_rmse_c'], color=OURS, linestyle='--', linewidth=1)
ax.text(cand.index.max(), mismatch['target_rmse_c'], 'target 0.3 °C ', color=OURS, va='bottom', ha='right', fontsize=8)
ax.axvline(mismatch['selected_bias'], color='#9C9C9C', linewidth=1)
ax.text(mismatch['selected_bias'], cand.rmse_c.max() * .92, f" selected {mismatch['selected_bias']}", fontsize=8, color=MUTED)
ax.set_xlabel('plant thermal bias'); ax.set_ylabel('one-hour Twin RMSE, °C'); ax.set_title('Plant–Twin thermal mismatch')
ax = axes[1]
items = sorted(parents.items(), key=lambda kv: kv[1])
ax.barh([k for k, _ in items], [v for _, v in items], color=DIAGNOSER, height=.6)
ax.set_xlabel('times chosen as a parent (fault nodes × houses)'); ax.set_title('EECL learned parents across houses')
ax.grid(axis='y', visible=False)
panel_labels(axes)
number = save(fig, 'calibrated_components'); plt.show()
caption(number, 'Components calibrated on FIT and CALIBRATION windows before the campaign.')
rows = []
for house, entry in houses_fit.items():
    if isinstance(entry, dict) and 'eecl_structure' in entry:
        rows.append(dict(house=house[-6:], dbn_threshold=entry['dbn_choice'][0], dbn_cpt=entry['dbn_choice'][1],
                         eecl_epsilon=entry['eecl_epsilon'], **{f'EECL parents: {k}': ', '.join(v) for k, v in entry['eecl_structure'].items()}))
display(cand.round(3))
pd.DataFrame(rows)
''')

outcome(key='A bias of **0.01** gives a one-hour Twin RMSE of **0.38 °C**, close to the 0.3 °C target and comparable to a '
            'well-identified grey-box building model. The DBN chooses the same threshold and CPT form in every house, while EECL\'s '
            'learned parents differ between houses.',
        interpretation='The realistic Twin is imperfect in a realistic, not adversarial, way. The reference-paper diagnosers learn '
                       'house-specific and partly spurious associations (for example cooling-capacity faults explained by EV grid '
                       'energy in some houses), which foreshadows their weaker accuracy and calibration in Chapter 3.')

card('A.4', 'The handover cohort and the LA-UPAHEM actors',
     question='How often is the house already out of contract when the methods take over, and how good are the trained LA-UPAHEM '
              'actors before the campaign?',
     why='The primary endpoint\'s meaning depends on the state at handover; the literature baseline\'s fairness depends on its '
         'training.',
     setup='`configs/simulation/handover_cohort_v3.json` (onset + 3 h, shared fallback prefix controller) and '
           '`configs/simulation/la_upahem_actors_v1.json` (the paper\'s full budget: 5 rounds × 5 candidates × 90 episodes; '
           'calibration-window metrics).')

code(r'''
cohort = read('configs/simulation/handover_cohort_v3.json')
entries = pd.DataFrame(cohort['entries'])
entries['building'] = entries['building'].fillna(REFERENCE)
print(f"handover_cohort_v3: {cohort['counts']}; prefix controller {cohort['prefix_controller']}, handover delay {cohort['handover_delay_h']} h")
display(entries.groupby('condition').agg(entries=('scenario', 'size'), violating_at_handover=('violating_at_handover', 'sum'),
                                         houses=('building', 'nunique'), scenarios=('scenario', 'nunique')))
display((entries.groupby(['scenario', 'condition']).violating_at_handover.mean().unstack() * 100).round(0)
        .rename(columns=lambda c: f'% violating at handover ({c})'))
actors = read('configs/simulation/la_upahem_actors_v1.json')['houses']
actor_rows = [dict(house=h[-6:], band=b, comfort_dh=a['calibration_metrics']['comfort_degree_hours'],
                   import_cost=a['calibration_metrics']['import_cost'], meets_band=a['calibration_metrics']['meets_calibration_band'])
              for h, v in actors.items() for b, a in v.items()]
pd.DataFrame(actor_rows).pivot_table(index='house', columns='band', values=['comfort_dh', 'import_cost']).round(2)
''')

outcome(key='At the 3-hour handover **21% of clean but 76% of realistic episodes already violate the service contract**. The '
            'LA-UPAHEM actors, trained with the paper\'s full budget, still produce 64–191 °C·h of comfort violation on calibration '
            'windows.',
        interpretation='Under realistic sensing the primary endpoint is mainly a test of *recovering from an existing violation*, '
                       'not of preventing one. Heating faults are violating in 88–89% of realistic episodes; battery, EV and PV faults '
                       'in 72%, entirely through the realistic sensing and thermal mismatch. The LA-UPAHEM actors already trade '
                       'comfort for cost before the campaign, which Chapter 8.4 confirms.')

md(r'''
## B. Held-out campaign details

**Order of events (provable from Git history).**
1. The confirmatory analysis script (`scripts/simulation/analyze_heldout.py`) was written and dry-run on development data; it
   reproduced the development preview (H1 +0.228).
2. The researcher approved the protocol on 2026-12-05. `configs/simulation/protocol_freeze_v1.json` records the SHA-256 of 32
   protocol files (configurations, cohort rules, the protocol document, the scorer, the campaign and analysis scripts) and was
   committed **before** any test-window run.
3. The runtime refuses every test window and test house unless that manifest is present, approved and unmodified.
4. The test houses were calibrated by the frozen per-house rules on their own fit and calibration windows, the held-out handover
   cohort was built by the frozen construction, and the held-out campaign `heldout_v1` ran the development design unchanged.

**Frozen decision rules.** H1: one-sided window-cluster bootstrap (10,000 resamples), supported if p < 0.05. Secondary family
H2a, H2b, H2c, H3, H4 (probe-eligible): Holm at familywise α = 0.05. Onset cohort: co-primary, never pooled. House-level and
clean-condition results: estimates only.
''')

code(r'''
freeze = read('configs/simulation/protocol_freeze_v1.json')
print(f"freeze {freeze['freeze_id']} (approved {freeze['approval']['date']}), code commit {freeze['code_commit'][:8]}, "
      f"{len(freeze['frozen_files'])} files hash-locked")
print(f"held-out runs: {len(held):,} assigned, {int((held.status != 'completed').sum())} not completed; "
      f"houses {held.building.nunique()}; windows {held.window.nunique()}")
counts = held[held.method == 'full'].groupby(['study', 'condition', 'cohort']).size().unstack('cohort', fill_value=0)
display(counts)
failed = held[held.status != 'completed']
failed[['study', 'method', 'building', 'scenario', 'condition', 'cohort', 'status']] if len(failed) else 'no failed runs'
''')

md(r'''
**Run completion.** The held-out campaign ran 78,720 runs (handover cohort 32,640, clean and realistic; onset cohort 23,040 per
condition; 15 methods, 4 houses, 8 test windows, 2 seeds). Two runs did not complete: both are supplementary diagnoser reruns (DBN
and EECL, TX house) that hit a transient Windows file-read error (`OSError 22`) on a configuration file. Both are *reactive,
infeasible* episodes, which never enter the verified-recovery denominator; per the frozen failure policy they stay in the data as
failures. No episode is unassessed.

**One disclosed deviation.** The three reference-paper diagnosers (DBN, EECL, Agentic FDD) need a per-house fit, which had not been
run for the test houses before the campaign, so their 11,808 runs on test houses stopped at start-up. The fit was then made by the
same rules on the test houses' fit and calibration windows only (`reference_diagnosers_v1_test.json`; the frozen file is
unchanged), and the runs were rerun under the frozen rerun rule (failure before the first controlled hour, one rule for all
methods), logged in `reports/experiments/heldout_v1_reruns.json` with the original failed records kept. These diagnosers are not in
the confirmatory family, so H1–H4 are unaffected. Code versions: 66,912 runs from commit 1d93ec0, the 11,808 reruns from a1b522c.

**Cohort size.** The realistic handover cohort on the reference house has 141 reactive, recoverable episodes in the 8 test windows,
against 92 in development (all 8 test windows contribute; 5 did in development).

**Development note.** The development campaign file now holds 216,144 runs in 16 studies: the 170,176 runs of the original
campaign plus the four `ablation_*` studies of the ablation-completion campaign (45,968 runs, Chapter 7.2).
''')

md(r'''
## C. Reproduction and task register

**Rebuild and execute this notebook** (no simulation is rerun; it reads the committed result files):

```
py -3.14 scripts/notebook/v2/build_v2.py
py -3.14 scripts/notebook/execute_notebook.py notebooks/HEMS_Final_Results_v2.ipynb
```

Figures are written to `reports/experiments/figures_v2/` as PNG and PDF, named `figCC_NN_<slug>` after their chapter and number.
Set `HEMS_RUN_TESTS=1` to run the contract tests in A.1.

**Where each project task is evidenced in this notebook.**

| Task | Status | Evidence (v2) |
|---|---|---|
| P7.9 | Done | Ch. 5: 3,870 replay-labelled Jev decisions; D5 gate (accept all), no gate at D1/D2; Jev at D1 frozen and tested on fresh held-out seeds (H5 supported) |
| P7.19, P7.20 | Open | Dashboard and backend work, excluded for now |
| P8.1 | Done | Protocol frozen 2026-12-05 before any test run (Appendix B) |
| P8.2 | Done | Ch. 3: held-out H2a–c, diagnostic accuracy, coverage, calibration, time to diagnosis |
| P8.3 | Done | Ch. 2.7–2.8: fault families and out-of-catalogue sensor bias, development and held-out |
| P8.4 | Done (null) | Ch. 4.2: H4 under the frozen probe policy |
| P8.5 | Done | Ch. 2, 8, 10: recovery, comfort, cost, EV, safety; avoidable interventions by frozen replay |
| P8.6 | Done (development, live) | Ch. 11.3: three agent topologies |
| P8.7 | Done (development, live) | Ch. 8.5: direct LLM scheduling vs the workflow |
| P8.8 | Done (development) | Ch. 4, 6, 7: ablations and the completed ablation grid |
| P8.9 | Done | Ch. 9 and 3.6: degradations, tolerance sensitivity, comfort handler and Kalman filter on fresh held-out seeds |
| P8.10 | Done | Frozen confirmatory analysis (Ch. 2–4); Jev non-inferiority (Ch. 5) |
| P8.11 | Done (reduced) | Ch. 11: pilots, repeatability, topologies, held-out backbone comparison; Ch. 2.5 live H1; Ch. 5 Jev |
| P8.12 | Done | Formula scorer used for every run; fixtures in the contract tests (A.1) |
| P8.13 | Done | H1–H4 frozen before the held-out run; Jev rules frozen in `jev_freeze_v1.json` |
| P8.14 | Done | Ch. 10.4: replay settings frozen and replicated on held-out windows |
| P8.15 | Done (scoped) | Cohort-separated results with failures kept; language interface and prevention out of scope (Ch. 12.4) |
| P9.x | Open | This notebook and the report feed P9.5/P9.6 |
''')
