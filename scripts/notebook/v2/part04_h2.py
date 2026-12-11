# Chapter 3: H2, the SCM against alternative diagnosers and the adaptive model. Exec'd by build_v2.py.
md(r'''
---
# Chapter 3 — H2: Is the causal model better than alternative diagnosers?

**Hypotheses H2a–H2c (secondary, Holm family).** Replacing the dynamic SCM by another diagnostic engine, with
everything else unchanged, lowers verified recovery: **H2a** a rule-based diagnoser, **H2b** a Bayesian diagnoser that
models observation noise, **H2c** an *adaptive model* that re-estimates five device parameters online with no causal model
and no abstention. Three diagnosers from the literature (DBN, EECL, Agentic FDD) are supplementary comparators.

Recovery (the endpoint) and diagnostic quality (accuracy, coverage, calibration) are reported separately: a diagnoser
can be accurate and still not help the planner, and vice versa.
''')

card('3.1', 'The confirmatory test of H2a–H2c on held-out data',
     question='Does our approach recover more often than the same workflow with another diagnoser?',
     why='This tests whether the *causal* model is what matters, or whether any reasonable diagnoser would do.',
     setup='Held-out realistic handover cohort, reference house, 141 recoverable episodes. H2a–H2c are tested with Holm '
           'correction (frozen protocol). The three reference-paper diagnosers are shown as supplementary estimates, not tests.',
     read='Right = our approach recovers more. Black diamonds: development estimate of the same contrast. The p column is '
          'Holm-adjusted for the three confirmatory rows.')

code(r'''
chapter(3)
sec = {r['hypothesis']: r for r in confirm['secondary_family']}
rows = []
for h, m in (('H2a', 'rule_diagnosis'), ('H2b', 'bayesian_diagnosis'), ('H2c', 'adaptive_model')):
    r = sec[h]
    dev_est = family_dev.set_index('hypothesis').loc[h, 'estimate']
    rows.append(dict(label=f'{h}: vs {mlabel(m)}', estimate=r['estimate'], ci_low=r['ci_low'], ci_high=r['ci_high'],
                     p=r['p_holm'], dev=dev_est, color=DIAGNOSER, n=r['n']))
rec_held = held_primary[held_primary.cohort == 'reactive, recoverable']
for m in ('dbn_diagnosis', 'eecl_diagnosis', 'agentic_fdd_diagnosis'):
    r = advantage(rec_held, m, 'verified_recovery')
    dv = advantage(rec_dev, m, 'verified_recovery')
    rows.append(dict(label=f'suppl.: vs {mlabel(m)}', estimate=r['estimate'], ci_low=r['ci_low'], ci_high=r['ci_high'],
                     p=np.nan, dev=dv['estimate'] if dv else np.nan, color='#7FB2DA', n=r['pairs']))
h2_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(11, 3.6))
fig.subplots_adjust(left=0.30, right=0.62)
forest(ax, h2_table, colors=list(h2_table.color), dev='dev', p='p', p_name='p_Holm',
       right_text='SCM workflow recovers more', left_text='alternative recovers more',
       xlabel='ours − alternative diagnoser, verified recovery (held-out)')
ax.axhline(2.5, color='#CFCFCF', linewidth=.8, linestyle='--')
ax.set_title('H2: the SCM workflow against alternative diagnosers (held-out test)')
number = save(fig, 'h2_heldout'); plt.show()
caption(number, 'Held-out advantage of our approach over the same workflow with another diagnoser. Upper block: the confirmatory '
        'H2 family (Holm-adjusted). Lower block: supplementary reference-paper diagnosers (estimates only). Diamonds: development estimates.')
h2_table.drop(columns='color').round(3)
''')

outcome(key='**H2a supported** (+25.5 points vs rule diagnosis, p_Holm < 0.001) and **H2c supported** (+29.8 points vs the '
            'adaptive model, p_Holm = 0.017); **H2b not supported** (+3.5 points vs Bayesian diagnosis, CI −9.1 to +19.7, p_Holm = 0.78).',
        interpretation='The causal workflow beats a diagnoser that stops working under noise (rule-based, which then behaves exactly '
                       'like diagnosis-free replanning) and a model that tracks parameter drift but has no notion of an unknown or '
                       'structural fault (adaptive model). It does **not** beat a well-specified Bayesian diagnoser: on this endpoint '
                       'the two are statistically indistinguishable, in development and on held-out data. The thesis cannot claim the '
                       'SCM is a better diagnoser than a Bayesian one.',
        caveats='H2b is underpowered at 8 windows (sample-size decision of 2026-12-01): "not supported" is an estimate near zero, '
                'not evidence of equality. The DBN and Agentic FDD rows equal the diagnosis-free result because these diagnosers '
                'almost never commit to a cause under realistic noise.')

card('3.2', 'Diagnostic quality: coverage, accuracy, false alarms and calibration',
     question='How well does each diagnoser name the true cause, how often does it commit, and how trustworthy are its probabilities?',
     why='Recovery depends on the whole loop. Diagnostic quality shows *why* a diagnoser helps or not, and is a secondary '
         'endpoint of the protocol.',
     setup='Hour-level scores after fault onset on the held-out test windows, reference house (existing held-out runs). '
           '*Coverage*: share of representable hours with a named cause. *Accuracy when emitted*: share of named causes that are '
           'right. *False alarms*: share of healthy hours with a named fault. *ECE*: expected calibration error of the top hypothesis.',
     read='One panel per metric. Hollow marker = clean condition, filled marker = realistic condition; the line joins them, so a '
          'long line means the diagnoser degrades under realistic sensing. Arrows in the titles give the better direction.')

code(r'''
p82 = json.loads((DATA / 'heldout_p82_p83.json').read_text())['p82']
METRICS = [('coverage', 'Coverage\n(higher is better →)'), ('accuracy_when_emitted', 'Accuracy when a cause is named\n(higher is better →)'),
           ('false_alarm_rate', 'False alarms on healthy hours\n(← lower is better)'), ('ece', 'Calibration error (ECE)\n(← lower is better)')]
diagnosers = [m for m in DIAGNOSER_ORDER]
fig, axes = plt.subplots(1, 4, figsize=(15, 3.4), sharey=True, gridspec_kw=dict(wspace=.18))
y = np.arange(len(diagnosers))[::-1]
for ax, (metric, title) in zip(axes, METRICS):
    for yi, m in zip(y, diagnosers):
        a = p82['reference house / clean'][m].get(metric)
        b = p82['reference house / realistic'][m].get(metric)
        c = DIAGNOSER_COLOR[m]
        if a is not None and b is not None:
            ax.plot([a, b], [yi, yi], color=c, linewidth=1.4, alpha=.6)
        if a is not None:
            ax.plot(a, yi, 'o', markerfacecolor='white', markeredgecolor=c, markersize=8, markeredgewidth=1.8)
        if b is not None:
            ax.plot(b, yi, 'o', color=c, markersize=8)
    ax.set_xlim(-0.03, 1.03); ax.set_title(title, fontsize=9.5); ax.grid(axis='y', visible=False)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _, m=metric: f'{v:.0%}' if m != 'ece' else f'{v:.1f}'))
axes[0].set_yticks(y, [DIAGNOSER_LABEL[m] for m in diagnosers])
axes[0].get_yticklabels()[0].set_fontweight('bold'); axes[0].get_yticklabels()[0].set_color(OURS)
axes[0].legend(handles=[Line2D([], [], marker='o', markerfacecolor='white', markeredgecolor=INK, linestyle='', label='clean'),
                        Line2D([], [], marker='o', color=INK, linestyle='', label='realistic')],
               loc='upper center', bbox_to_anchor=(2.2, -0.12), ncol=2)
panel_labels(axes)
number = save(fig, 'h2_diagnostic_quality'); plt.show()
caption(number, 'Diagnostic quality on held-out windows (reference house). The DBN names no cause at all under realistic sensing, '
        'so its accuracy-when-emitted marker is missing there.')
tables = {k: pd.DataFrame(v).T[['coverage', 'accuracy_when_emitted', 'correct_or_withheld', 'false_alarm_rate', 'ece']].astype(float)
          .rename(index=DIAGNOSER_LABEL) for k, v in p82.items()}
pd.concat(tables, axis=0).round(3)
''')

outcome(key='On clean data the SCM is the **most precise and best-calibrated** diagnoser (78% accuracy when it names a cause, '
            'ECE 0.22, no false alarms). Under realistic sensing it **abstains almost always** (coverage 1%), and the Bayesian '
            'diagnoser is the only one that keeps working (62% coverage, 54% accuracy, ECE 0.34).',
        interpretation='The SCM\'s detection thresholds were calibrated on noise-free data; low sensor noise pushes most of its evidence '
                       'below them. It then abstains instead of guessing, so it causes no false actions, but gives the planner little '
                       'information. Recovery stays high (3.1) because the workflow plans over the plausible causes while the SCM '
                       'abstains. EECL keeps naming causes under noise but is mostly wrong and raises false alarms in nine of ten healthy hours.',
        caveats='On the three test houses the frozen per-house calibration chose wider residual scales, so the SCM names causes in '
                '48% of realistic hours there, at the price of more false alarms (table, "all four houses").')

card('3.3', 'Calibration: can the diagnosers\' probabilities be trusted?',
     question='When a diagnoser says it is 80% sure, is it right 80% of the time?',
     why='The planner weights causes by their probability. Over-confident probabilities make the planner commit to wrong causes.',
     setup='Development onset cohort, reference house, hour-level top-hypothesis probability against correctness; bins with fewer '
           'than 30 hours are hidden. Only diagnosers that output a distribution over the 10 SCM hypotheses are shown.',
     read='A well-calibrated diagnoser follows the dashed diagonal; points below it are over-confident. ECE in the legend (lower is better).')

code(r'''
dsel = diag[diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')]
bins = np.linspace(0, 1, 11)
fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True, gridspec_kw=dict(wspace=.08))
ece_rows = []
for ax, (study, cond) in zip(axes, (('main', 'clean'), ('realistic', 'realistic'))):
    rel = dsel[(dsel.study == study) & (dsel.condition == cond) & dsel.top_prob.notna()].copy()
    rel['bin'] = np.clip(np.digitize(rel.top_prob, bins) - 1, 0, 9)
    ax.plot([0, 1], [0, 1], color='#9C9C9C', linewidth=1, linestyle='--')
    ax.fill_between([0, 1], [0, 1], [0, 0], color='#FBEDE5', alpha=.6, zorder=0)
    ax.text(.97, .05, 'over-confident', ha='right', fontsize=7.5, color=MUTED, style='italic')
    for method in [m for m in DIAGNOSER_ORDER if m in set(rel.method)]:
        part = rel[rel.method == method]
        table = part.groupby('bin').agg(confidence=('top_prob', 'mean'), accuracy=('top_correct', 'mean'), n=('top_correct', 'size'))
        ece = expected_calibration_error(part.top_prob, part.top_correct.astype(bool))
        ece_rows.append(dict(condition=cond, diagnoser=DIAGNOSER_LABEL[method], hours=len(part), ece=ece,
                             mean_confidence=part.top_prob.mean(), accuracy=part.top_correct.mean()))
        shown = table[table.n >= 30]
        ax.plot(shown.confidence, shown.accuracy, 'o-', color=DIAGNOSER_COLOR[method], markersize=5 if method != 'full' else 7,
                linewidth=1.3 if method != 'full' else 3, label=f'{DIAGNOSER_LABEL[method]} (ECE {ece:.2f})',
                zorder=5 if method == 'full' else 3)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_xlabel('stated probability of the top hypothesis')
    ax.set_title(f'Reliability diagram, {cond}'); ax.legend(fontsize=7.4, loc='upper left')
axes[0].set_ylabel('share of hours in which it was correct')
panel_labels(axes)
number = save(fig, 'h2_calibration'); plt.show()
caption(number, 'Reliability diagrams (development). Shaded: region of over-confidence.')
pd.DataFrame(ece_rows).round(3)
''')

outcome(key='The SCM is the best-calibrated diagnoser on clean data (ECE 0.23); the reference-paper diagnosers state 93–99% '
            'confidence at about 50% accuracy. Under realistic noise only the Bayesian diagnoser stays calibrated (ECE ≈ 0.34).',
        interpretation='Calibration supports the causal design on clean data and identifies the same weakness as 3.2: the SCM\'s few '
                       'probabilities under noise are badly over-confident. Modelling observation noise explicitly, as the Bayesian '
                       'diagnoser does, is what keeps probabilities honest under realistic sensing.',
        caveats='Development data; the held-out ECE values in 3.2 agree.')

card('3.4', 'Which faults each diagnoser gets right, and how fast',
     question='Do the diagnosers differ by fault family, and how long do they need to name the exact cause?',
     why='Fault families stress different parts of a diagnoser (single, joint, sequential, out-of-catalogue); speed decides how '
         'early the planner can act on a diagnosis.',
     setup='Development onset cohort, realistic condition: accuracy when a cause is named, by family. Time to diagnosis: hours '
           'from onset until the exact true cause set is first named, clean and realistic.',
     read='Heat map: darker blue = more accurate; "–" = the diagnoser never named a cause in that family.')

code(r'''
by_family = (dsel[(dsel.study == 'realistic') & dsel.representable].groupby(['family', 'method'])
             .apply(lambda d: d[d.emitted].correct.mean() if d.emitted.any() else np.nan).unstack())
by_family = by_family.reindex([f for f in FAMILY_ORDER if f in by_family.index])
by_family = by_family[[m for m in DIAGNOSER_ORDER if m in by_family.columns]]
fig, ax = plt.subplots(figsize=(9, 4.8))
heat(ax, by_family, vmin=0, vmax=1, fmt='{:.0%}', xlabels=[DIAGNOSER_LABEL[m] for m in by_family.columns], rotate=25, fontsize=7.8)
ax.get_xticklabels()[0].set_fontweight('bold'); ax.get_xticklabels()[0].set_color(OURS)
ax.set_title('Accuracy when a cause is named, by fault family (development, realistic)')
number = save(fig, 'h2_accuracy_by_family'); plt.show()
caption(number, 'Accuracy of named causes by fault family; under realistic sensing several diagnosers name causes in only a few hours, '
        'so some cells rest on small numbers.')
ttd = compared[compared.study.isin(['main', 'realistic']) & compared.method.isin(DIAGNOSER_ORDER) & compared.ttd_reached.notna()]
ttd_summary = ttd.groupby(['condition', 'method']).agg(episodes=('ttd_reached', 'size'), reached_share=('ttd_reached', 'mean'),
                                                        median_hours=('ttd_hours', 'median')).round(2)
print('Time to the exact true cause set (hours from onset):')
ttd_summary.rename(index=DIAGNOSER_LABEL, level=1)
''')

outcome(key='Under realistic sensing the Bayesian diagnoser is the most accurate in almost every family and still reaches the exact '
            'cause in most episodes; the SCM reaches it in few. On clean data every diagnoser that gets there needs a median of about 5 hours.',
        interpretation='Correctness, coverage and speed must be read together. A diagnoser that is precise when it speaks but rarely '
                       'speaks under noise is safe, but leaves the planner to hedge, which our approach does.',
        caveats='Development data; family cells with few named causes are noisy.')

card('3.5', 'A closer look at the adaptive-model baseline (H2c)',
     question='Where does online parameter adaptation compete with the causal workflow, and where does it fail?',
     why='The adaptive model is the strongest non-causal competitor; knowing where it fails explains what the causal model adds.',
     setup='Development onset cohort, same episodes for every condition. (a) Advantage of our approach on recovery and comfort under each '
           'sensing/model condition. (b) Comfort difference per scenario on clean data.',
     read='(a) Right = our approach better. (b) Bars to the right: the adaptive model loses more comfort than ours in that scenario; to '
          'the left: it does better.')

code(r'''
rows = []
for cond, ref_study in (('clean', 'main'), ('noise_low', 'robustness'), ('noise_high', 'robustness'),
                        ('twin_mismatch', 'robustness'), ('thermal_mismatch_plant', 'robustness'), ('realistic', 'realistic')):
    ref = frame[(frame.study == ref_study) & (frame.condition == cond) & (frame.method == 'full')]
    ada = frame[(frame.condition == cond) & (frame.method == 'adaptive_model')
                & frame.study.isin(['adaptive', 'robustness', 'realistic'] if cond != 'clean' else ['adaptive'])]
    data = pd.concat([ref, ada])
    for metric in ('verified_recovery', 'comfort_dh'):
        sub = data[data.cohort == 'reactive, recoverable'] if metric == 'verified_recovery' else data
        r = advantage(sub, 'adaptive_model', metric)
        if r:
            rows.append(dict(condition=CONDITION_LABEL[cond], **r))
adaptive_table = pd.DataFrame(rows)
clean_pair = pd.concat([frame[(frame.study == 'main') & (frame.method == 'full')], frame[(frame.study == 'adaptive') & (frame.condition == 'clean')]])
by_scenario = clean_pair.groupby(['scenario', 'method']).comfort_dh.mean().unstack()
by_scenario['diff'] = by_scenario['adaptive_model'] - by_scenario['full']
by_scenario = by_scenario[by_scenario['diff'].abs() > 0.05].sort_values('diff')
fig = plt.figure(figsize=(15, 4.6))
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.1], wspace=1.0)
for k, (metric, title, unit) in enumerate((('verified_recovery', 'Recovery', 'ours − adaptive'), ('comfort_dh', 'Comfort violation avoided', '°C·h'))):
    ax = fig.add_subplot(gs[0, k])
    sub = adaptive_table[adaptive_table.metric == metric].assign(label=lambda t: t.condition)
    forest(ax, sub, color=DIAGNOSER, fmt='{:+.2f}', xlabel=unit, fontsize=7.8, annotate=False)
    ax.set_title(title)
ax = fig.add_subplot(gs[0, 2])
y = np.arange(len(by_scenario))
ax.barh(y, by_scenario['diff'], color=[OURS if v > 0 else DIAGNOSER for v in by_scenario['diff']], height=.6)
ax.axvline(0, color='#7A7A7A', linewidth=1)
ax.set_yticks(y, by_scenario.index, fontsize=7.6); ax.grid(axis='y', visible=False)
ax.set_xlabel('adaptive − ours, comfort violation (°C·h)')
ax.set_title('Per scenario, clean')
ax.text(0.98, 0.02, 'ours better →', transform=ax.transAxes, ha='right', fontsize=7.5, color=OURS)
ax.text(0.02, 0.98, '← adaptive better', transform=ax.transAxes, ha='left', va='top', fontsize=7.5, color=DIAGNOSER)
panel_labels(fig.axes)
number = save(fig, 'h2c_adaptive'); plt.show()
caption(number, '(a, b) Advantage of our approach over the adaptive model under each condition (development onset cohort). '
        '(c) Scenario-level comfort difference on clean data; scenarios with |difference| ≤ 0.05 °C·h are omitted.')
adaptive_table[['condition', 'metric', 'pairs', 'estimate', 'ci_low', 'ci_high']].round(3)
''')

outcome(key='The adaptive model is close to our approach when the fault is a **parameter change** (it even wins on comfort under '
            'device Twin mismatch and for moderate heating loss) and loses when the fault **changes the structure** of the problem '
            '(full heating loss, cascades, the out-of-catalogue sensor bias) or under plant–Twin thermal mismatch.',
        interpretation='This is the closest non-causal competitor and should be presented as such. What the causal model adds is the '
                       'ability to represent several causes, unknown causes and abstention; on held-out windows, which contain more '
                       'such episodes, the gap became significant (H2c, 3.1).',
        caveats='Development onset cohort; H2c\'s development estimate was positive but not significant after Holm correction.')

card('3.6', 'Can recalibrating the SCM repair its noise weakness?',
     question='If the SCM\'s detection thresholds are re-selected for the sensor-noise level, does recovery improve?',
     why='3.2 traced the SCM\'s weakness to thresholds calibrated on noise-free data. This tests the obvious fix.',
     setup='Development robustness episodes, low and high sensor noise. SCM thresholds re-selected on CALIBRATION windows for each '
           'noise model (`scm_policy_noise_low/high.json`) versus the noise-free calibration, on identical episodes; for our approach '
           'and its robust variant.',
     read='Each pair of bars is one method and noise level: grey = noise-free calibration, colour = sensor-aware calibration.')

code(r'''
aware_map = {'noise_low': 'noise_low_aware', 'noise_high': 'noise_high_aware'}
sa = frame[frame.study.isin(['robustness', 'sensor_aware']) & frame.method.isin(['full', 'full_robust'])
           & frame.condition.isin(list(aware_map) + list(aware_map.values()))]
rows = []
for base, aware in aware_map.items():
    for method in ('full', 'full_robust'):
        for policy, cond in (('noise-free calibration', base), ('sensor-aware calibration', aware)):
            sub = sa[(sa.condition == cond) & (sa.method == method)]
            rec = sub[sub.cohort == 'reactive, recoverable']
            rows.append(dict(noise=base.replace('noise_', '') + ' noise', method=method, policy=policy,
                             verified_recovery=rec.verified_recovery.mean(), recoverable=len(rec),
                             comfort_dh=sub.comfort_dh.mean(), cost=sub.cost.mean()))
sa_table = pd.DataFrame(rows)
fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw=dict(wspace=.3))
groups = sa_table[['method', 'noise']].drop_duplicates().reset_index(drop=True)
x = np.arange(len(groups))
for ax, (metric, title, fmt) in zip(axes, (('verified_recovery', 'Verified recovery (higher is better)', '{:.0%}'),
                                           ('comfort_dh', 'Comfort violation, °C·h (lower is better)', '{:.1f}'))):
    for off, policy in ((-.2, 'noise-free calibration'), (.2, 'sensor-aware calibration')):
        vals = [sa_table[(sa_table.method == g.method) & (sa_table.noise == g.noise) & (sa_table.policy == policy)][metric].iloc[0]
                for g in groups.itertuples()]
        colors = ['#C9C9C9' if policy.startswith('noise-free') else mcolor(g.method) for g in groups.itertuples()]
        ax.bar(x + off, vals, width=.38, color=colors)
        for xi, v in zip(x + off, vals):
            ax.text(xi, v, fmt.format(v), ha='center', va='bottom', fontsize=7.5)
    ax.set_xticks(x, [f'{mlabel(g.method)}\n{g.noise}' for g in groups.itertuples()], fontsize=7.8)
    ax.set_title(title); ax.grid(axis='x', visible=False)
axes[0].set_ylim(0, 1.1)
axes[0].legend(handles=[Patch(color='#C9C9C9', label='noise-free calibration'), Patch(color=OURS, label='sensor-aware calibration')],
               loc='lower left', fontsize=7.5)
panel_labels(axes)
number = save(fig, 'h2_sensor_aware'); plt.show()
caption(number, 'Effect of re-selecting the SCM thresholds for the sensor-noise level (development robustness episodes).')
sa_table.round(3)
''')

outcome(key='Recalibration helps at **low noise** (ours 91% → 95%, robust variant 84% → 95%) but at **high noise** it lowers our '
            'approach\'s recovery (91% → 85%) while helping the robust variant (75% → 88%).',
        interpretation='Noise-aware thresholds let the SCM name more causes; that helps only while the evidence is good, or when the '
                       'planner also hedges against wrong diagnoses. The noise weakness is only partly fixable by recalibration; robust '
                       'planning (Chapter 8) and observation filtering (Chapter 9) are the more dependable fixes.',
        caveats='Development data only; not part of the confirmatory family.')
