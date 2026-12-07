# Held-out confirmatory part; exec'd by build_final.py (uses md, code, reading).
md(r'''
---
# Part VII — Held-out confirmatory test (protocol_freeze_v1)

Everything above uses development data. This part reports the single pre-registered test on data that no
earlier step touched: the **8 test windows** of `stratified_split_v2` (2 per season, seeds 2022 and 2023), on the
reference house and the **three held-out test houses** (one per climate).

**Order of events (provable from Git history):**

1. The confirmatory analysis script (`scripts/simulation/analyze_heldout.py`) was written and dry-run on
   development data. It reproduced the development preview of II.2 (H1 +0.228).
2. The researcher approved the protocol (2026-12-05). `configs/simulation/protocol_freeze_v1.json` records the
   SHA-256 of 32 protocol files: configurations, cohort rules, the protocol document, the scorer, and the
   campaign and analysis scripts. It was committed **before** any test-window run.
3. The runtime refuses every test window and test house unless that manifest is present, approved and
   unmodified (`hems_sim.experiments.protocol_freeze`). Changing any frozen file after the freeze stops
   held-out execution.
4. The test houses were calibrated by the frozen per-house rules on their own fit and calibration windows.
   The held-out handover cohort was built by the frozen construction (onset + 3 h, `shared_fallback` prefix).
   Then the held-out campaign `heldout_v1` ran the development design unchanged.

**Frozen decision rules.**
* H1 (primary): full − diagnosis-free verified recovery on the realistic handover cohort, reference house.
  Window-cluster bootstrap with 10,000 resamples; supported if the one-sided p < 0.05.
* Secondary family: H2a, H2b, H2c, H3 and H4 (probe-eligible), Holm-corrected at familywise α = 0.05.
* Onset cohort: co-primary, reported beside the primary result and never pooled with it.
* House-level and clean-condition results are estimates only.
''')
code(r'''
HELD = ROOT / 'reports/experiments'
freeze = json.loads((ROOT / 'configs/simulation/protocol_freeze_v1.json').read_text())
confirm = json.loads((HELD / 'heldout_v1_confirmatory.json').read_text())
held = pd.read_csv(HELD / 'heldout_v1_runs.csv.gz', low_memory=False)
held['building'] = held['building'].fillna(REFERENCE)
held['condition'] = held['condition'].fillna('clean')
print(f"freeze {freeze['freeze_id']} (approved {freeze['approval']['date']}), code commit {freeze['code_commit'][:8]}, "
      f"{len(freeze['frozen_files'])} files hash-locked")
print(f"held-out runs: {len(held):,} assigned, {int((held.status != 'completed').sum())} not completed; "
      f"splits {sorted(held.split.unique())}; houses {held.building.nunique()}; windows {held.window.nunique()}")
counts = (held[held.method == 'full'].groupby(['study', 'condition', 'cohort']).size()
          .unstack('cohort', fill_value=0))
counts
''')
reading('heldout_data')
code(r'''
LABEL = {'H2a': 'H2a: full − rule diagnosis', 'H2b': 'H2b: full − Bayesian diagnosis',
         'H2c': 'H2c: full − adaptive model', 'H3': 'H3: full − no Twin ranking', 'H4': 'H4: active − passive (probe-eligible)'}
rows = [dict(hypothesis='H1 (primary)', label='H1: full − diagnosis-free', p=confirm['H1']['p_one_sided'],
             p_kind='one-sided', **{k: confirm['H1'].get(k) for k in ('estimate', 'ci_low', 'ci_high', 'n', 'windows', 'supported')})]
for r in confirm['secondary_family']:
    rows.append(dict(hypothesis=r['hypothesis'], label=LABEL[r['hypothesis']], p=r['p_holm'], p_kind='Holm',
                     **{k: r.get(k) for k in ('estimate', 'ci_low', 'ci_high', 'n', 'windows', 'supported')}))
co = confirm['H1_onset_co_primary']
rows.append(dict(hypothesis='H1 onset (co-primary)', label='H1 onset: full − diagnosis-free', p=co.get('p_one_sided'),
                 p_kind='one-sided', **{k: co.get(k) for k in ('estimate', 'ci_low', 'ci_high', 'n', 'windows', 'supported')}))
heldout_table = pd.DataFrame(rows)
dev_estimate = dict(zip(family.hypothesis, family.estimate))
dev_estimate['H1 (primary)'] = dev_estimate.get('H1')
_onset = onset_contrasts['realistic']
_onset = _onset[(_onset.comparison == 'Diagnosis-free') & (_onset.metric == 'verified_recovery')]
dev_estimate['H1 onset (co-primary)'] = float(-_onset.mean_diff.iloc[0]) if len(_onset) else np.nan
heldout_table['development_estimate'] = heldout_table.hypothesis.map(dev_estimate)
fig, ax = plt.subplots(figsize=(10, 3.8))
y = np.arange(len(heldout_table))[::-1]
for yi, (_, r) in zip(y, heldout_table.iterrows()):
    color = AQUA if r.supported else SLATE
    if r.n:
        ax.hlines(yi, r.ci_low, r.ci_high, color=color, linewidth=2.2)
        ax.plot(r.estimate, yi, 'o', color=color, markeredgecolor='white', markersize=8)
    if pd.notna(r.development_estimate):
        ax.plot(r.development_estimate, yi, 'D', color=ORANGE, markersize=5, alpha=.8)
    ax.text(1.01, yi, f" {r.p_kind} p = {r.p:.3f}" if r.p is not None else '', transform=ax.get_yaxis_transform(),
            va='center', fontsize=8, color=MUTED)
ax.axvline(0, color='#9c9c9c', linewidth=1)
ax.set_yticks(y, heldout_table.label); ax.grid(axis='y', visible=False)
ax.legend(handles=[plt.Line2D([], [], color=AQUA, marker='o', label='held-out, supported'),
                   plt.Line2D([], [], color=SLATE, marker='o', label='held-out, not supported'),
                   plt.Line2D([], [], color=ORANGE, marker='D', linestyle='', label='development estimate')],
          fontsize=8, loc='lower right')
ax.set_xlabel('difference in verified recovery (positive = hypothesis direction)')
ax.set_title('Held-out confirmatory test: realistic handover cohort, reference house, 8 test windows', loc='left')
fig.tight_layout(); save(fig, '19_heldout_confirmatory'); plt.show()
heldout_table.drop(columns='label').round(4)
''')
reading('heldout_confirmatory')
code(r'''
gen = confirm['generalisation']
rows = []
for house, r in gen['per_house_realistic'].items():
    role = 'reference (development)' if house == REFERENCE else 'held-out test house'
    climate = held[held.building == house].climate.iloc[0] if (held.building == house).any() else ''
    rows.append(dict(scope=f"{house.split('-')[-1]} ({climate}), {role}", **{k: r.get(k) for k in ('estimate', 'ci_low', 'ci_high', 'n', 'windows')}))
for name, label in (('all_houses_realistic', 'all 4 houses, realistic (two-stage)'),
                    ('all_houses_clean', 'all 4 houses, clean (two-stage)'), ('reference_clean', 'reference house, clean'),
                    ('onset_all_houses_realistic', 'onset cohort, all 4 houses, realistic')):
    rows.append(dict(scope=label, **{k: gen[name].get(k) for k in ('estimate', 'ci_low', 'ci_high', 'n', 'windows')}))
houses_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(10, 3.6))
plot = houses_table[houses_table.n.fillna(0) > 0]
dot_interval(ax, plot.rename(columns={'estimate': 'mean_diff'}), plot.scope)
ax.set_xlabel('full − diagnosis-free verified recovery')
ax.set_title('Held-out generalisation of H1 (estimation only)', loc='left')
fig.tight_layout(); save(fig, '20_heldout_houses'); plt.show()
houses_table.round(3)
''')
reading('heldout_houses')
code(r'''
primary_held = held[(held.study == 'handover_v3') & (held.condition == 'realistic') & (held.building == REFERENCE)
                    & (held.cohort == 'reactive, recoverable')]
primary_dev = handover[(handover.condition == 'realistic') & (handover.cohort == 'reactive, recoverable')]
order = ['full', 'full_robust', 'full_causal', 'bayesian_diagnosis', 'full_active', 'no_twin_ranking', 'adaptive_model',
         'agentic_fdd_diagnosis', 'dbn_diagnosis', 'rule_diagnosis', 'diagnosis_free', 'optimizer_only',
         'eecl_diagnosis', 'rule_based']
compare = pd.DataFrame(dict(development=primary_dev.groupby('method').verified_recovery.mean(),
                            held_out=primary_held.groupby('method').verified_recovery.mean())).reindex(order).dropna(how='all')
fig, ax = plt.subplots(figsize=(10, 4))
x = np.arange(len(compare))
ax.bar(x - .2, compare.development, .4, color=SLATE, label='development (5 windows with recoverable episodes)')
ax.bar(x + .2, compare.held_out, .4, color=BLUE, label='held-out test windows')
ax.set_xticks(x, [METHOD_LABEL.get(m, m) for m in compare.index], rotation=35, ha='right')
ax.set_ylabel('verified recovery'); ax.set_ylim(0, 1.05); ax.legend(fontsize=8)
ax.set_title('Verified recovery by method, realistic handover cohort, reference house', loc='left')
fig.tight_layout(); save(fig, '21_heldout_methods'); plt.show()
endpoints = pd.DataFrame([dict(endpoint=k, **{c: v.get(c) for c in ('estimate', 'ci_low', 'ci_high', 'n')})
                          for k, v in confirm['secondary_endpoints'].items()])
display(compare.round(3)); endpoints.round(3)
''')
reading('heldout_methods')
