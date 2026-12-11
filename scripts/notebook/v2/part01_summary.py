# Executive summary: verdict scorecard, method overview on held-out data, key findings. Exec'd by build_v2.py.
md(r'''
---
# Executive summary

**What the thesis tests.** An LLM home energy manager is extended with three components: a **dynamic structural
causal model (SCM)** that diagnoses faults and can abstain, a **digital Twin** kept synchronised with the house that
evaluates candidate actions, and an **independent safety gate** that checks every command. The question is whether this
combination restores the home's service contract after equipment faults more often than the same agent without them,
and than alternative diagnosers and published controllers.

The two figures below give the answer. Each detail is developed in the chapters that follow.
''')

code(r'''
# Cohorts reused throughout the notebook (development data).
handover = frame[(frame.study == 'handover_v3') & (frame.building == REFERENCE)]          # primary cohort, reference house
onset_cohort = pd.concat([frame[frame.study == 'main'], frame[frame.study == 'realistic'],
                          frame[frame.study == 'adaptive']])                                # co-primary cohort
held_primary = held[(held.study == 'handover_v3') & (held.condition == 'realistic') & (held.building == REFERENCE)]

# Development estimates of each hypothesis (same contrasts as the frozen protocol, on development windows).
FAMILY = [('H1', 'diagnosis_free'), ('H2a', 'rule_diagnosis'), ('H2b', 'bayesian_diagnosis'),
          ('H2c', 'adaptive_model'), ('H3', 'no_twin_ranking'), ('H4', 'full_active')]
rec_dev = handover[(handover.condition == 'realistic') & (handover.cohort == 'reactive, recoverable')]
dev_rows = []
for name, comparison in FAMILY:
    d = paired(rec_dev, 'full', comparison, 'verified_recovery')
    mean, low, high, draws = cluster_bootstrap(d, return_draws=True)
    if name == 'H4':   # H4 asks whether ACTIVE is better than passive
        dev_rows.append(dict(hypothesis=name, estimate=mean, ci_low=low, ci_high=high, p_one_sided=float((draws <= 0).mean()), pairs=len(d)))
    else:
        dev_rows.append(dict(hypothesis=name, estimate=-mean, ci_low=-high, ci_high=-low, p_one_sided=float((draws >= 0).mean()), pairs=len(d)))
family_dev = pd.DataFrame(dev_rows)
secondary = family_dev.hypothesis != 'H1'
family_dev.loc[secondary, 'p_holm'] = holm(family_dev.loc[secondary, 'p_one_sided'].to_numpy())
d = paired(onset_cohort[(onset_cohort.condition == 'realistic') & (onset_cohort.cohort == 'reactive, recoverable')],
           'full', 'diagnosis_free', 'verified_recovery')
m, lo, hi = cluster_bootstrap(d)
dev_onset = dict(estimate=-m, ci_low=-hi, ci_high=-lo)
hs1_scen = frame[frame.study == 'hs1'][['scenario', 'condition']].drop_duplicates()
hs1 = frame[frame.study == 'hs1'].merge(hs1_scen, on=['scenario', 'condition'])
d = paired(hs1[(hs1.condition == 'clean') & (hs1.cohort == 'reactive, recoverable')], 'full_lookahead', 'full_conditional', 'verified_recovery')
m, lo, hi = cluster_bootstrap(d)
dev_hs1 = dict(estimate=m, ci_low=lo, ci_high=hi, pairs=len(d))
jev_dev = json.loads((DATA / 'live_jev_dev.json').read_text())['contrasts']['jev_D1_minus_llm_only']
jev_held = json.loads((DATA / 'jev_heldout.json').read_text())['h5']
display(family_dev.round(4))
''')

code(r'''
# ---- Figure 0.1: hypothesis scorecard ------------------------------------------------------------------------------
chapter(0)
QUESTION = {
    'H1': 'H1  Causal diagnosis vs diagnosis-free replanning',
    'H1o': 'H1  same, onset cohort (co-primary)',
    'H2a': 'H2a  SCM vs rule-based diagnoser',
    'H2b': 'H2b  SCM vs Bayesian diagnoser',
    'H2c': 'H2c  SCM vs adaptive model (no causal model)',
    'H3': 'H3  Twin ranking of candidates',
    'H4': 'H4  Active probing vs passive diagnosis',
    'H5': 'H5  Jev at D1 vs LLM-only (non-inferiority)',
    'HS1': 'H-S1  Conditional 3-step plans vs single action'}
dev = family_dev.set_index('hypothesis')
sec = {r['hypothesis']: r for r in confirm['secondary_family']}
rows = [dict(key='H1', **{k: confirm['H1'][k] for k in ('estimate', 'ci_low', 'ci_high')}, p=confirm['H1']['p_one_sided'],
             supported=confirm['H1']['supported'], dev=dev.loc['H1', 'estimate'], evidence='held-out'),
        dict(key='H1o', **{k: confirm['H1_onset_co_primary'][k] for k in ('estimate', 'ci_low', 'ci_high')},
             p=confirm['H1_onset_co_primary']['p_one_sided'], supported=confirm['H1_onset_co_primary']['supported'],
             dev=dev_onset['estimate'], evidence='held-out')]
for h in ('H2a', 'H2b', 'H2c', 'H3', 'H4'):
    r = sec[h]
    rows.append(dict(key=h, estimate=r['estimate'], ci_low=r['ci_low'], ci_high=r['ci_high'], p=r['p_holm'],
                     supported=r['supported'], dev=dev.loc[h, 'estimate'], evidence='held-out'))
rows.append(dict(key='H5', estimate=jev_held['estimate'], ci_low=jev_held['ci95_window_cluster'][0],
                 ci_high=jev_held['ci95_window_cluster'][1], p=np.nan, supported=jev_held['verdict'] == 'supported',
                 dev=jev_dev['estimate'], evidence='held-out (fresh seeds)'))
rows.append(dict(key='HS1', estimate=dev_hs1['estimate'], ci_low=dev_hs1['ci_low'], ci_high=dev_hs1['ci_high'], p=np.nan,
                 supported=False, dev=np.nan, evidence='development only'))
score = pd.DataFrame(rows)
score['label'] = score.key.map(QUESTION)

fig, ax = plt.subplots(figsize=(13, 5.4))
fig.subplots_adjust(left=0.30, right=0.60)
colors = [SUPPORTED if s else NOT_SUPPORTED for s in score.supported]
forest(ax, score, colors=colors, dev='dev', p='p', p_name='p', left_text='against the hypothesis',
       right_text='supports the hypothesis', xlabel='difference in verified recovery (share of recoverable episodes)')
for yi, (_, r) in zip(np.arange(len(score))[::-1], score.iterrows()):
    verdict = 'SUPPORTED' if r.supported else 'NOT SUPPORTED'
    ax.text(1.66, yi, f' {verdict} ', transform=ax.get_yaxis_transform(), va='center', ha='left', fontsize=7.8,
            fontweight='bold', color='white', bbox=dict(boxstyle='round,pad=0.3', fc=SUPPORTED if r.supported else NOT_SUPPORTED, ec='none'))
    ax.text(2.06, yi, r.evidence, transform=ax.get_yaxis_transform(), va='center', fontsize=7.6, color=MUTED)
ax.axhline(len(score) - 2.5, color='#CFCFCF', linewidth=.8, linestyle='--')
ax.axhline(1.5, color='#CFCFCF', linewidth=.8, linestyle='--')
ax.set_title('Hypothesis scorecard: the pre-registered held-out test and its development preview')
ax.legend(handles=[Line2D([], [], marker='o', color=SUPPORTED, label='held-out estimate, hypothesis supported'),
                   Line2D([], [], marker='o', color=NOT_SUPPORTED, markerfacecolor='white', label='held-out estimate, not supported'),
                   Line2D([], [], marker='D', color=INK, linestyle='', markersize=4, label='development estimate')],
          loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=3, fontsize=7.8)
number = save(fig, 'hypothesis_scorecard'); plt.show()
caption(number, 'One row per hypothesis. Dots and bars: held-out estimate and 95% window-cluster interval, oriented so that '
        'right = the hypothesis direction (for H5, Jev at D1 minus LLM-only, with the −0.05 non-inferiority margin). Black '
        'diamonds: the development estimate of the same contrast. Verdicts follow the frozen rules: one-sided p < 0.05 for H1, '
        'Holm-adjusted p < 0.05 for H2a–H4, lower 95% bound above −0.05 for H5. H-S1 was supplementary and never tested on held-out data.')
score[['key', 'estimate', 'ci_low', 'ci_high', 'p', 'dev', 'supported', 'evidence']].round(4)
''')

code(r'''
# ---- Figure 0.2: our approach against every competitor on the held-out primary cohort ---------------------------
methods = [m for m in METHOD_ORDER if m in set(held_primary.method)]
rec_held = held_primary[held_primary.cohort == 'reactive, recoverable']
faults = held_primary[held_primary.cohort.isin(['reactive, recoverable', 'reactive, infeasible'])]
recovery = per_method(rec_held, 'verified_recovery', methods).sort_values('value', ascending=False, kind='stable')
order = list(recovery.method)
comfort = per_method(faults, 'comfort_dh', order).set_index('method').reindex(order).reset_index()
cost = per_method(faults, 'cost', order).set_index('method').reindex(order).reset_index()

fig, axes = plt.subplots(1, 3, figsize=(14.5, 5.6), sharey=True, gridspec_kw=dict(wspace=0.55))
method_dots(axes[0], recovery, xlabel='verified recovery (higher is better)', fmt='{:.0%}', xlim=(0, 1.04), show_n=False)
method_dots(axes[1], comfort, xlabel='comfort violation, °C·h per episode (lower is better)', fmt='{:.1f}', show_n=False)
method_dots(axes[2], cost, xlabel='energy cost per episode (lower is better)', fmt='{:.2f}', show_n=False)
axes[0].set_title('Recovery after a fault')
axes[1].set_title('Comfort cost of the fault')
axes[2].set_title('Energy cost')
ref = recovery.set_index('method').loc['full', 'value']
axes[0].axvline(ref, color=OURS, linewidth=1, linestyle=':')
role_legend(axes[0], ['ours', 'variant', 'ablated', 'diagnoser', 'conventional'], loc='upper center',
            bbox_to_anchor=(1.9, -0.11), ncol=5)
panel_labels(axes)
fig.suptitle('Held-out test: our approach against every compared method (realistic condition, reference house, 8 test windows)',
             x=0.01, ha='left', fontweight='bold', fontsize=11, y=1.0)
number = save(fig, 'heldout_method_overview'); plt.show()
caption(number, f'Methods sorted by verified recovery on the {len(rec_held[rec_held.method == "full"])} recoverable held-out episodes '
        f'(a); comfort violation (b) and energy cost (c) over all {len(faults[faults.method == "full"])} fault episodes of the same cohort '
        '(recoverable and infeasible). Bars: 95% window-cluster bootstrap intervals. Our approach is highlighted; the dotted line in (a) marks '
        'its recovery. Colours give each method\'s role (see the colour key).')
pd.DataFrame({'recovery': recovery.set_index('method').value, 'comfort_dh': comfort.set_index('method').value,
              'cost': cost.set_index('method').value}).rename(index=METHOD_LABEL).round(3)
''')

md(r'''
### Key findings

1. **The central claim is confirmed on unseen data (H1).** On the pre-registered held-out test, our approach restores
   94% of recoverable fault episodes against 69% for the same agent replanning without diagnosis: **+25.5 points**
   (95% CI +15.5 to +35.1, p < 0.001). The onset co-primary (+23.6 points) and all three unseen test houses agree (Chapter 2).
2. **The benefit comes from planning under diagnostic uncertainty, not from naming the fault.** Under realistic sensor
   noise the SCM names a cause in only about 1–2% of hours, yet the workflow still recovers, because it plans over the
   plausible causes instead of assuming a healthy house (Chapters 2–3).
3. **The causal workflow beats rule-based diagnosis and online model adaptation (H2a, H2c confirmed)** but **not a
   well-specified Bayesian diagnoser (H2b not supported)**, which is the only diagnoser that keeps working under noise (Chapter 3).
4. **Of the Twin's two roles, synchronisation matters and ranking does not.** Removing synchronisation costs 7–16
   recovery points; removing ranking costs nothing measurable (H3 not supported). Active probing (H4) and conditional
   plans (H-S1) add nothing either (Chapters 4, 6).
5. **The advantage is largest where the thesis motivates it:** cascading and simultaneous faults (+0.7 and +0.3 to
   +0.5 recovery on held-out windows), and abstention is the right answer for faults outside the catalogue (Chapter 2).
6. **The recommended configuration is "ours + robust when uncertain"** (99% held-out recovery), at a small cost premium (Chapter 8).
7. **Published controllers and direct LLM scheduling recover far less:** the adapted El Makroum and LA-UPAHEM controllers
   restore about 10% of their recoverable episodes; an LLM that schedules the devices directly restores 72% against 100%
   for the same LLM inside the workflow (Chapter 8).
8. **Safety holds everywhere** (0 physical and 0 authority violations in every development and held-out run) and the
   comfort gain costs about **+0.46 energy-cost units per episode** (Chapter 10).
9. **The workflow is robust to the LLM backbone,** and a small local model (Jev) can take over routing decisions without loss (H5, Chapter 11).

### Chapter map

| Chapter | Question | Main evidence |
|---|---|---|
| 1 Experimental design | How were the experiments built and what was run? | split, methods, cohorts, statistics, held-out lock |
| 2 H1 Causal diagnosis | Does causal diagnosis improve recovery? | held-out test, development, houses, live LLM, fault families |
| 3 H2 Diagnosers | Is the SCM a better diagnoser than the alternatives? | held-out H2a–c, accuracy, coverage, calibration |
| 4 H3 & H4 Twin and probing | Do Twin ranking and active probing help? | held-out H3/H4, Twin synchronisation |
| 5 H5 Jev delegation | Can a small local model take over decisions? | replay-labelled traces, held-out non-inferiority |
| 6 H-S1 Conditional plans | Do multi-step plans beat single actions? | development only |
| 7 Ablation studies | Which components carry the effect? | every arm, cohort and condition |
| 8 Comparison with other approaches | How does our approach compare with other methods? | all methods, literature controllers, direct LLM scheduling |
| 9 Robustness | How do noise and model mismatch change the picture? | sensing and model degradations, fixes tested on held-out seeds |
| 10 Safety, regret and cost | Is it safe, efficient and affordable? | safety gate, counterfactual regret, computation, tariff |
| 11 LLM backbones and agent design | Does the choice of LLM or topology matter? | live pilots, repeatability, backbones, topologies |
| 12 Synthesis | What does it all mean, and what are the limits? | verdict table, findings, limitations |
| Appendix | Preconditions, held-out run details, reproduction, task register | |
''')
