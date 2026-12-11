# Chapter 7: ablation studies (one-component changes, completed ablation grid, D2 fix). Exec'd by build_v2.py.
md(r'''
---
# Chapter 7: Ablation studies. Which components carry the effect?

The hypothesis chapters compared our approach with *other methods*. This chapter changes **one element of a method at a
time** and keeps everything else fixed, on identical episodes. Each arm's reference is the same method without the
change. It answers a different question: which parts of the workflow are responsible for its results, which are dead
weight, and which hurt.

All results in this chapter are **development evidence** (development windows and houses); none was part of the
pre-registered confirmatory test.

| Section | Ablation set | Cohorts |
|---|---|---|
| 7.1 | Nine one-component changes, with paired intervals | onset cohort, reference house, clean and realistic |
| 7.2 | The completed ablation grid: every arm on every cohort and condition | handover cohort, four degradations, nine houses |
| 7.3 | Repairing the D2 diagnosis check that 7.1 and 7.2 flag as harmful | every ablation cohort |
''')

card('7.1', 'One-component changes on the onset cohort',
     question='When one element of the workflow is removed, added or replaced, how do recovery, comfort and cost change?',
     why='A component that can be removed without loss should not be claimed as a contribution. A component whose removal '
         'hurts badly is where the method\'s value lies.',
     setup='Ablation study: 24 scenarios, 8 development windows × 2 seeds, reference house, onset cohort. Each arm is paired with '
           'the same method without the change: clean arms with the `main` study, realistic arms with the `realistic` study. '
           'Recovery over the oracle-recoverable episodes; comfort and cost over all episodes.',
     read='Each row is one change. Positive (right) = **the change improves** the outcome; the shaded left half = the change '
          'hurts. Circles: realistic condition; squares: clean. Filled = 95% interval excludes zero. Colour: green = a part of '
          'our workflow removed; light vermillion = something added to our workflow; grey = a change to a comparator.')

code(r'''
chapter(7)
ARMS = [('full', 'twin_unsynced', 'removed', 'Ours: Twin never re-synchronised (open loop)'),
        ('full_robust', 'no_abstention', 'removed', 'Ours + robust: abstention removed'),
        ('full_robust', 'no_confounded', 'removed', 'Ours + robust: confounded status removed'),
        ('full', 'd2', 'added', 'Ours: + D2 diagnosis check'),
        ('full', 'd2_no_abstention', 'added', 'Ours: + D2, no abstention'),
        ('full', 'd2_no_confounded', 'added', 'Ours: + D2, no confounded status'),
        ('full', 'blocking_gate', 'added', 'Ours: blocking gate'),
        ('diagnosis_free', 'blocking_gate', 'comparator', 'Diagnosis-free: blocking gate'),
        ('rule_based', 'blocking_gate', 'comparator', 'Rule-based HEMS: blocking gate')]
KIND_COLOR = {'removed': ABLATED, 'added': VARIANT, 'comparator': CONVENTIONAL}


def change_effect(arm, ref, metric, method):
    """Paired effect of a one-component change, oriented so that POSITIVE = the change improves the outcome."""
    r = arm_vs_reference(arm, ref, metric, method)          # positive = reference better
    if not r:
        return None
    return dict(estimate=-r['estimate'], ci_low=-r['ci_high'], ci_high=-r['ci_low'], pairs=r['pairs'],
                reference_mean=r['ours_mean'], arm_mean=r['comparator_mean'])


ablation = frame[frame.study == 'ablation']
rows = []
for method, variant, kind, label in ARMS:
    for cond, ref_study in (('clean', 'main'), ('realistic', 'realistic')):
        ref = frame[(frame.study == ref_study) & (frame.condition == cond) & (frame.method == method) & (frame.variant == '')]
        arm = ablation[(ablation.condition == cond) & (ablation.method == method) & (ablation.variant == variant)]
        for metric in ('verified_recovery', 'comfort_dh', 'cost', 'gate_rejections'):
            r = change_effect(arm, ref, metric, method)
            if r:
                rows.append(dict(arm=label, kind=kind, condition=cond, metric=metric, **r))
ablation_table = pd.DataFrame(rows)

fig, axes = plt.subplots(1, 3, figsize=(15, 5.4), sharey=True, gridspec_kw=dict(wspace=0.12))
labels = [a[3] for a in ARMS]
y = np.arange(len(labels))[::-1]
for ax, (metric, title, unit) in zip(axes, (('verified_recovery', 'Verified recovery', 'change in recovery (share)'),
                                            ('comfort_dh', 'Comfort violation avoided', '°C·h per episode'),
                                            ('cost', 'Energy cost saved', 'cost units per episode'))):
    sub = ablation_table[ablation_table.metric == metric].set_index(['arm', 'condition'])
    lo_all, hi_all = [], []
    for yi, (method, variant, kind, label) in zip(y, ARMS):
        c = KIND_COLOR[kind]
        for cond, dy, marker in (('realistic', .17, 'o'), ('clean', -.17, 's')):
            if (label, cond) not in sub.index:
                continue
            r = sub.loc[(label, cond)]
            sig = r.ci_low > 1e-12 or r.ci_high < -1e-12
            ax.hlines(yi + dy, r.ci_low, r.ci_high, color=c, linewidth=2.2, alpha=1 if cond == 'realistic' else .75)
            ax.plot(r.estimate, yi + dy, marker, color=c, markersize=7 if marker == 'o' else 6, markeredgewidth=1.6,
                    markerfacecolor=c if sig else 'white', markeredgecolor=c, zorder=4)
            lo_all.append(r.ci_low); hi_all.append(r.ci_high)
    span = max(abs(min(lo_all)), abs(max(hi_all))) * 1.08
    ax.set_xlim(-span, span); ax.axvspan(-span, 0, color=SHADE, zorder=0); ax.axvline(0, color='#7A7A7A', linewidth=1)
    trans = mtransforms.blended_transform_factory(ax.transData, ax.transAxes)
    ax.text(0, 1.005, '← the change hurts  ', transform=trans, ha='right', va='bottom', fontsize=7.6, color=MUTED)
    ax.text(0, 1.005, '  the change helps →', transform=trans, ha='left', va='bottom', fontsize=7.6, color=OURS)
    ax.set_title(title); ax.set_xlabel(unit); ax.grid(axis='y', visible=False)
    for yi in y[:-1]:
        ax.axhline(yi - .5, color=GRID, linewidth=.8)
axes[0].set_yticks(y, labels)
axes[2].legend(handles=[Line2D([], [], marker='o', color=MUTED, linestyle='', label='realistic'),
                        Line2D([], [], marker='s', color=MUTED, linestyle='', label='clean'),
                        Patch(color=ABLATED, label='part of ours removed'), Patch(color=VARIANT, label='added to ours'),
                        Patch(color=CONVENTIONAL, label='change to a comparator')],
               loc='upper left', bbox_to_anchor=(1.02, 1.0), fontsize=8)
panel_labels(axes)
number = save(fig, 'ablation_onset'); plt.show()
caption(number, 'Paired effect of each one-component change against the same method without it (development onset cohort, '
        'reference house). Positive = the change improves the outcome.')
show = ablation_table[ablation_table.metric.isin(['verified_recovery', 'comfort_dh', 'cost'])]
show.pivot_table(index='arm', columns=['condition', 'metric'], values='estimate', sort=False).reindex(labels).round(3)
''')

outcome(key='**Twin synchronisation is the one component whose removal hurts everywhere:** an open-loop Twin loses 7.2 points of '
            'recovery clean (CI −13.6 to −1.6) and **16.2 points realistic (CI −28.9 to −1.0)**, with +5 to +6 °C·h more comfort '
            'violation. Adding the **D2 diagnosis check hurts** (−4.9 points realistic, more gate rejections).',
        interpretation='''
* **What carries the effect:** keeping the Twin synchronised to the measured state. A drifted Twin under-predicts the heating
  that is needed; its lower cost only reflects that it does less.
* **Abstention is useful under noise for the robust variant:** removing it lowers realistic recovery by 15.5 points (CI −40.2
  to 0.0) and adds +1.28 °C·h (CI 0.51 to 2.18).
* **Dead weight:** the confounded-status handling and the blocking gate change nothing for our workflow (differences exactly 0):
  its proposals already pass the gate.
* **The gate protects weak controllers:** for the rule-based HEMS the blocking gate adds +58 points of recovery and −20 °C·h when
  clean (+38 points realistic), by replacing its failing commands with the validated fallback.
* **D2 is harmful as designed:** a second LLM check of the diagnosis rejects reasonable plans more often than it catches bad
  ones. Section 7.3 traces the cause and tests a repair.''',
        caveats='One house, 8 development windows; several intervals are wide and touch zero. The robust variant\'s abstention effect '
                'rests on few window-seed pairs.')

card('7.2', 'The completed ablation grid',
     question='Do the conclusions of 7.1 hold on the primary handover cohort, under each sensing and model degradation, and on '
              'the nine other development houses?',
     why='7.1 used one cohort and one house. A component that matters only in one setting is a weaker contribution than one that '
         'matters everywhere.',
     setup='Ablation-completion campaign (`run_ablation_v2.py`, 45,968 runs, 0 failures): every arm on the handover cohort (clean, '
           'realistic), the four robustness conditions, and the nine development houses (realistic handover cohort). References '
           '(ours, ours + robust, diagnosis-free, rule-based) come from the same episodes. Verified recovery over the '
           'oracle-recoverable episodes of each column.',
     read='The number in each cell is the arm\'s recovery. The **colour** is the change against the arm\'s own reference in the '
          'same column (blue = better than its reference, brown = worse, white = no change); reference rows are outlined. '
          '"–" = not run in that column.')

code(r'''
rec_all = frame[frame.cohort == 'reactive, recoverable']
ARM = {('full', ''): ('Ours (reference)', 'full'), ('full_robust', ''): ('Ours + robust (reference)', 'full_robust'),
       ('diagnosis_free', ''): ('Diagnosis-free (reference)', 'diagnosis_free'),
       ('rule_based', ''): ('Rule-based HEMS (reference)', 'rule_based'),
       ('full', 'twin_unsynced'): ('Ours: open-loop Twin', 'full'), ('no_twin_ranking', ''): ('Ours: no Twin ranking', 'full'),
       ('full', 'd2'): ('Ours + D2 check', 'full'), ('full', 'd2_no_abstention'): ('Ours + D2, no abstention', 'full'),
       ('full', 'd2_no_confounded'): ('Ours + D2, no confounded status', 'full'),
       ('full', 'blocking_gate'): ('Ours: blocking gate', 'full'),
       ('full_robust', 'no_abstention'): ('Ours + robust: no abstention', 'full_robust'),
       ('full_robust', 'no_confounded'): ('Ours + robust: no confounded status', 'full_robust'),
       ('full_lookahead', ''): ('Ours: 3-h look-ahead (single action)', 'full'),
       ('full_conditional', ''): ('Ours: conditional 3-step plan', 'full'),
       ('diagnosis_free', 'blocking_gate'): ('Diagnosis-free: blocking gate', 'diagnosis_free'),
       ('rule_based', 'blocking_gate'): ('Rule-based HEMS: blocking gate', 'rule_based')}
REF_ROW = {'full': 'Ours (reference)', 'full_robust': 'Ours + robust (reference)',
           'diagnosis_free': 'Diagnosis-free (reference)', 'rule_based': 'Rule-based HEMS (reference)'}
COLUMNS = {'handover\nclean': (('handover_v3', 'ablation_handover'), 'clean', True),
           'handover\nrealistic': (('handover_v3', 'ablation_handover'), 'realistic', True),
           'low noise': (('robustness', 'ablation_robustness'), 'noise_low', True),
           'high noise': (('robustness', 'ablation_robustness'), 'noise_high', True),
           'plant–Twin\nthermal mismatch': (('robustness', 'ablation_robustness'), 'thermal_mismatch_plant', True),
           'device Twin\nmismatch': (('robustness', 'ablation_robustness'), 'twin_mismatch', True),
           '9 houses\nrealistic': (('handover_v3', 'ablation_houses'), 'realistic', False)}
values, counts = {}, {}
for col, (studies, cond, reference_house) in COLUMNS.items():
    sel = rec_all[rec_all.study.isin(studies) & (rec_all.condition == cond)
                  & ((rec_all.building == REFERENCE) if reference_house else (rec_all.building != REFERENCE))]
    out = sel.groupby(['method', 'variant']).restored.agg(['mean', 'size'])
    values[col] = {ARM[k][0]: v['mean'] for k, v in out.iterrows() if k in ARM}
    counts[col] = int(out.loc[('full', ''), 'size']) if ('full', '') in out.index else np.nan
grid = pd.DataFrame(values).reindex([v[0] for v in ARM.values()]).dropna(how='all')
ref_of = {v[0]: REF_ROW[v[1]] for v in ARM.values()}
delta = grid.copy()
for row in grid.index:
    delta.loc[row] = grid.loc[row] - grid.loc[ref_of[row]] if ref_of[row] in grid.index else np.nan

fig, ax = plt.subplots(figsize=(12.5, 0.42 * len(grid) + 1.6))
norm = TwoSlopeNorm(vcenter=0, vmin=-0.6, vmax=0.6)
image = ax.imshow(delta.to_numpy(dtype=float).clip(-0.6, 0.6), cmap=RECOVERY_CMAP, norm=norm, aspect='auto')
rgba = image.cmap(image.norm(np.nan_to_num(delta.to_numpy(dtype=float).clip(-0.6, 0.6))))
for i, row in enumerate(grid.index):
    for j, col in enumerate(grid.columns):
        v = grid.iloc[i, j]
        if pd.isna(v):
            ax.text(j, i, '–', ha='center', va='center', fontsize=8, color='#B0B0B0')
            continue
        lum = 0.299 * rgba[i, j, 0] + 0.587 * rgba[i, j, 1] + 0.114 * rgba[i, j, 2]
        bold = row.endswith('(reference)')
        ax.text(j, i, f'{v:.2f}', ha='center', va='center', fontsize=8, color='white' if lum < .5 else INK,
                fontweight='bold' if bold else 'normal')
for i, row in enumerate(grid.index):
    if row.endswith('(reference)'):
        ax.add_patch(plt.Rectangle((-.5, i - .5), grid.shape[1], 1, fill=False, edgecolor=OURS if row.startswith('Ours (') else INK,
                                   linewidth=1.4, zorder=5))
ax.axhline(3.5, color=INK, linewidth=1.2)
ax.set_xticks(range(grid.shape[1]), [f'{c}\n(n={counts[c]})' for c in grid.columns], fontsize=8)
ax.set_yticks(range(grid.shape[0]), grid.index)
ax.get_yticklabels()[0].set_color(OURS); ax.get_yticklabels()[0].set_fontweight('bold')
ax.xaxis.tick_top(); ax.grid(False)
for s in ax.spines.values():
    s.set_visible(False)
ax.set_xticks(np.arange(-.5, grid.shape[1], 1), minor=True); ax.set_yticks(np.arange(-.5, grid.shape[0], 1), minor=True)
ax.grid(which='minor', color='white', linewidth=1.2); ax.tick_params(which='minor', length=0)
cbar = fig.colorbar(image, ax=ax, fraction=.025, pad=.02)
cbar.set_label('recovery − the arm\'s own reference')
ax.set_title('Verified recovery of every ablation arm in every cohort (number) and its change against its reference (colour)', pad=48)
number = save(fig, 'ablation_grid'); plt.show()
caption(number, 'Completed ablation grid (development). n = recoverable episodes of our approach in the column. Colour is the '
        'change against the arm\'s own reference row (outlined) in the same column; values below −0.6 or above +0.6 are '
        'drawn at the end of the scale.')
grid.round(3)
''')

outcome(key='**Synchronisation is the most important component in every column:** without it recovery falls from 0.99 to 0.85 '
            '(clean handover), 0.73 (realistic handover) and 0.69 (nine houses). **The D2 check collapses under poor sensing** '
            '(0.54 instead of 0.91 at high noise, 0.07 instead of 1.00 under device Twin mismatch).',
        interpretation='''
* **Abstention and the confounded status matter little for our workflow,** which ranks by the belief in any case. For the robust
  variant, removing abstention *raises* high-noise recovery from 0.75 to 0.91: the worst-case ranking is what fails under pure
  noise, not abstention itself.
* **No Twin ranking** stays within one point of ours on the reference house and two points on the nine houses (0.97 vs 0.99),
  consistent with the held-out H3 null result (Chapter 4).
* **Look-ahead and conditional plans** match ours on the handover cohort and the houses; their small onset-cohort difference is
  discussed with H-S1 (Chapter 6).
* **The gate lifts the rule-based HEMS** from 0.03 to 0.73 on the clean handover cohort and changes nothing for the workflow arms.''',
        caveats='Development data only; the robustness columns have few recoverable episodes (28 under device Twin mismatch, one '
                'window), so single cells there can move by tens of points.')

card('7.3', 'Repairing the D2 diagnosis check',
     question='Why does the D2 check fail under poor sensing, and does a one-line change to its routing repair it?',
     why='D2 is part of the agent design (an LLM re-validates the diagnosis before planning). A component that hurts must be '
         'either removed or fixed, and the fix must be shown not to cost anything elsewhere.',
     setup='Diagnosis: with D2 enabled, an hour whose diagnosis abstains is sent to the fallback controller. Fix (opt-in '
           '`d2_abstention="replan"`): an unusable diagnosis now replans from candidates ranked without it. Rerun on the 1,184 '
           'recoverable D2 episodes of every ablation cohort (`d2_policy_dev.json`). The default keeps the original routing, '
           'which the Jev traces (Chapter 5) were labelled with.',
     read='For each cohort: recovery of the original D2 routing (hollow), the repaired routing (filled vermillion) and our workflow '
          'without D2 (black tick). An arrow from hollow to filled = the repair\'s gain.')

code(r'''
d2 = json.loads((DATA / 'd2_policy_dev.json').read_text())
COHORT_NAME = {'ablation/clean': 'onset, clean', 'ablation/realistic': 'onset, realistic',
               'ablation_handover/clean': 'handover, clean', 'ablation_handover/realistic': 'handover, realistic',
               'ablation_robustness/noise_low': 'low noise', 'ablation_robustness/noise_high': 'high noise',
               'ablation_robustness/thermal_mismatch_plant': 'plant–Twin thermal mismatch',
               'ablation_robustness/twin_mismatch': 'device Twin mismatch', 'ablation_houses/realistic': '9 houses, realistic'}
d2_table = pd.DataFrame([dict(cohort=COHORT_NAME.get(k, k), episodes=v['episodes'], original=v['recovery_d2_original'],
                              repaired=v['recovery_d2_replan'], without_d2=v['recovery_full_without_d2'],
                              gain=v['replan_minus_original'], gain_ci_low=v['ci95_vs_original'][0],
                              gain_ci_high=v['ci95_vs_original'][1], repaired_minus_full=v['replan_minus_full'])
                         for k, v in d2.items()])
fig, ax = plt.subplots(figsize=(10.5, 0.45 * len(d2_table) + 1.3))
fig.subplots_adjust(right=0.7)
y = np.arange(len(d2_table))[::-1]
for yi, (_, r) in zip(y, d2_table.iterrows()):
    if r.repaired - r.original > 0.005:
        ax.annotate('', xy=(r.repaired, yi), xytext=(r.original, yi),
                    arrowprops=dict(arrowstyle='-|>', color=OURS, lw=1.5, shrinkA=4, shrinkB=5))
    ax.plot(r.original, yi, 'o', markerfacecolor='white', markeredgecolor=VARIANT, markeredgewidth=1.8, markersize=8, zorder=4)
    ax.plot(r.repaired, yi, 'o', color=OURS, markersize=8, zorder=5)
    ax.plot(r.without_d2, yi, '|', color=INK, markersize=16, markeredgewidth=2, zorder=6)
    ax.text(1.02, yi, f'{r.gain:+.2f}  [{r.gain_ci_low:+.2f}, {r.gain_ci_high:+.2f}]  (n={r.episodes})',
            transform=ax.get_yaxis_transform(), va='center', fontsize=7.8, family='DejaVu Sans Mono',
            color=OURS if r.gain_ci_low > 0 else INK)
ax.set_yticks(y, d2_table.cohort); ax.set_xlim(0, 1.04); ax.grid(axis='y', visible=False)
ax.set_xlabel('verified recovery (recoverable D2 episodes)')
ax.legend(handles=[Line2D([], [], marker='o', markerfacecolor='white', markeredgecolor=VARIANT, linestyle='', label='D2, original routing'),
                   Line2D([], [], marker='o', color=OURS, linestyle='', label='D2, repaired routing'),
                   Line2D([], [], marker='|', color=INK, linestyle='', markersize=12, markeredgewidth=2, label='ours without D2')],
          loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=3, fontsize=8)
ax.set_title('D2 diagnosis check: original vs repaired abstention routing (gain and 95% CI at right)')
number = save(fig, 'd2_repair'); plt.show()
caption(number, 'Recovery of the workflow with the D2 diagnosis check before and after the routing repair, per ablation cohort '
        '(development). The black tick is our workflow without D2 on the same episodes.')
d2_table.round(3)
''')

outcome(key='The repair brings the D2 workflow **to the level of our workflow without D2 in every cohort**: device Twin mismatch '
            '0.07 → 1.00, high noise 0.54 → 0.91, realistic onset 0.78 → 0.83.',
        interpretation='D2 itself was not the problem; **sending every abstaining hour to the fallback was.** Under noise the SCM abstains '
                       'often (Chapter 3), so the original routing switched control off exactly when it was needed. With the repair, '
                       'D2 is harmless but still adds nothing measurable, so the recommended configuration leaves it out.',
        caveats='Post-hoc development fix, not tested on held-out data; the default routing is kept so that earlier results and the '
                'Jev labels stay reproducible.')
