# Chapter 8: comparison with other approaches (all methods, onset cohort, comfort by scenario, literature controllers,
# direct LLM scheduling, recommended configuration). Exec'd by build_v2.py.
md(r'''
---
# Chapter 8: Comparison with other approaches

Chapters 2–3 tested pre-registered contrasts one at a time. This chapter puts **our approach next to every other
method** at once, on recovery, comfort and cost, and adds the comparisons that were not part of the confirmatory family:
the adapted controllers from the literature and a live LLM that schedules the home directly. It ends with the
configuration the evidence recommends.

| Section | Comparison | Data |
|---|---|---|
| 8.1 | Our approach against every compared method | held-out primary cohort, with the development estimate |
| 8.2 | Recovery by method when control starts at fault onset | development and held-out onset cohorts |
| 8.3 | Where comfort is lost: method × scenario | held-out primary cohort |
| 8.4 | Adapted literature controllers (El Makroum et al.; LA-UPAHEM) | development, their own scenarios, 10 houses |
| 8.5 | The same LLM scheduling directly vs inside our workflow | development, live gpt-6-luna |
| 8.6 | The recommended configuration: ours + robust when uncertain | every cohort, development and held-out |
''')

card('8.1', 'Our approach against every compared method',
     question='On the confirmatory data, by how much does our approach beat (or trail) each other method on recovery, comfort and '
              'cost?',
     why='The hypothesis tests cover four comparators. Examiners will ask where the remaining ten methods stand and what the '
         'recovery advantage costs.',
     setup='Held-out primary cohort: realistic handover cohort, reference house, 8 test windows × 2 seeds. Recovery over the 141 '
           'oracle-recoverable episodes; comfort and cost over every episode of the cohort. Paired differences, window-cluster '
           'bootstrap. Black diamonds: the same contrast on development data. Only H1 and H2a–c are confirmatory; the other rows '
           'are estimates.',
     read='Every panel shows the **advantage of our approach** (right = ours better). Row colour = the comparator\'s role. For cost, '
          'a negative value means our approach is more expensive.')

code(r'''
chapter(8)
COMPARATORS = [m for m in METHOD_ORDER if m != 'full']
held_rows = advantages(held_primary, COMPARATORS, ['verified_recovery', 'comfort_dh', 'cost'])
dev_rows = advantages(handover[handover.condition == 'realistic'], COMPARATORS, ['verified_recovery', 'comfort_dh', 'cost'])
all_methods = held_rows.merge(dev_rows[['comparator', 'metric', 'estimate']].rename(columns={'estimate': 'development'}),
                              on=['comparator', 'metric'], how='left')
fig, axes = plt.subplots(1, 3, figsize=(16, 6.0), sharey=True, gridspec_kw=dict(wspace=0.3))
for ax, (metric, title, unit, fmt) in zip(axes, (('verified_recovery', 'Recovery', 'ours − comparator (share)', '{:+.2f}'),
                                                 ('comfort_dh', 'Comfort', 'comparator − ours (°C·h)', '{:+.1f}'),
                                                 ('cost', 'Energy cost', 'comparator − ours (cost units)', '{:+.2f}'))):
    sub = all_methods[all_methods.metric == metric].set_index('comparator').reindex(COMPARATORS).reset_index()
    forest(ax, sub, colors=[mcolor(m) for m in sub.comparator], dev='development', annotate=False,
           left_text='comparator better', right_text='ours better', xlabel=unit)
    for yi, (_, r) in zip(np.arange(len(sub))[::-1], sub.iterrows()):
        ax.text(1.03, yi, fmt.format(round(r.estimate, 6) + 0.0), transform=ax.get_yaxis_transform(), ha='left', va='center',
                fontsize=7.4, color=INK, family='DejaVu Sans Mono')
    ax.set_title(title)
for tick, m in zip(axes[0].get_yticklabels(), sub.comparator):
    tick.set_color(mcolor(m) if METHOD_ROLE[m] != 'variant' else '#B4561E')
axes[2].legend(handles=[Patch(color=ROLE_COLOR[r], label=ROLE_LABEL[r]) for r in ('variant', 'ablated', 'diagnoser', 'conventional')]
               + [Line2D([], [], marker='D', color=INK, linestyle='', markersize=5, label='development estimate')],
               loc='upper left', bbox_to_anchor=(1.18, 1), fontsize=8)
panel_labels(axes)
number = save(fig, 'all_methods_heldout'); plt.show()
caption(number, 'Advantage of our approach over every compared method on the held-out primary cohort (realistic handover '
        'cohort, reference house). Numbers right of each panel are the held-out estimates; diamonds are development estimates.')
all_methods.assign(method=all_methods.comparator.map(mlabel))[['method', 'metric', 'pairs', 'ours_mean', 'comparator_mean',
                                                               'estimate', 'ci_low', 'ci_high', 'development']].round(3)
''')

outcome(key='Against diagnosis-free, optimizer-only, rule, DBN, EECL and Agentic FDD diagnosis, the adaptive model and the '
            'rule-based HEMS, the recovery interval of our approach **excludes zero** (+0.26 to +0.79). Against its own variants, the '
            'Bayesian diagnoser and the "no Twin ranking" arm the difference is small and not established; the robust variant is '
            'slightly ahead (−0.05). The comfort '
            'advantage mirrors the recovery one; **the price is a higher energy cost** against most comparators (comfort +3.48 '
            '°C·h vs diagnosis-free, at +0.46 cost).',
        interpretation='''
The ranking of the methods replicates development: the diamonds sit close to the held-out dots in almost every row. Three groups
emerge.
* **Methods that plan for the fault** (our approach, its variants, the Bayesian diagnoser, no Twin ranking) recover 91–99%.
* **Methods that, under realistic noise, effectively plan as if the house were healthy** (diagnosis-free, optimizer only, rule
  diagnosis, DBN, Agentic FDD) all land on the same value (68.8%): their diagnosers stop naming causes, and nothing replaces them.
* **Methods with a wrong or no fault model** (EECL, the adaptive model, the rule-based HEMS) do worst.

Comfort and recovery move together, and both cost energy: the methods that do less are cheaper because they do less, not because
they are more efficient (Chapter 10).''',
        caveats='One house; only H1 and H2a–c are confirmatory, the other rows are held-out estimates without multiplicity control.')

card('8.2', 'Recovery by method when control starts at fault onset',
     question='Does the ranking of the methods change when they control the house from the moment the fault starts (the onset '
              'cohort), rather than taking over three hours later?',
     why='The onset cohort is the co-primary design. In development it was the one place where our approach looked weak under '
         'realistic sensing, so the held-out result matters.',
     setup='Onset cohort, reference house: development clean (`main` study) and realistic (`realistic` study), and the held-out '
           'realistic onset cohort. Recovery over the oracle-recoverable episodes; bars are window-cluster 95% intervals.',
     read='One row per method, coloured by role, our approach highlighted. Compare the middle panel (development, realistic) with '
          'the right panel (held-out, realistic).')

code(r'''
onset_held = held[(held.study == 'realistic') & (held.condition == 'realistic') & (held.building == REFERENCE)]
panels = (('Development, clean', onset_cohort[onset_cohort.condition == 'clean']),
          ('Development, realistic', onset_cohort[onset_cohort.condition == 'realistic']),
          ('Held-out, realistic', onset_held))
tables = [per_method(data[data.cohort == 'reactive, recoverable'], 'verified_recovery', METHOD_ORDER) for _, data in panels]
common = [m for m in METHOD_ORDER if all(m in set(t.method) for t in tables)]
fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.4), sharey=True, gridspec_kw=dict(wspace=0.32))
for ax, (title, _), table in zip(axes, panels, tables):
    table = table.set_index('method').reindex(common).reset_index()
    method_dots(ax, table, xlim=(0, 1.04), fmt='{:.2f}', show_n=False, xlabel='verified recovery')
    ax.set_title(f"{title}\n(n={int(table.n.max())} recoverable episodes)")
panel_labels(axes)
number = save(fig, 'onset_by_method'); plt.show()
caption(number, 'Verified recovery by method on the onset cohort (reference house). Development onset recovery of our approach '
        'under realistic sensing (middle) is the weak spot that the held-out data (right) did not reproduce.')
''')

outcome(key='In development, realistic onset recovery of our approach was **0.83**, below the robust variant (1.00), the Bayesian '
            'diagnoser (0.99) and no Twin ranking (0.98). On held-out data it recovers **0.96**, and the onset co-primary H1 '
            'contrast is confirmed (+0.236, CI +0.192 to +0.287).',
        interpretation='The development weakness was a property of two difficult development window-seed pairs and of the strict '
                       'comfort endpoint (Chapter 9.2), not of the method. The **robust variant** is the most consistent arm across '
                       'both cohorts and both conditions, which is why it is the recommended configuration (8.6).',
        caveats='The development realistic onset cohort has 142 recoverable episodes from 8 windows; the gap of our approach comes '
                'from two window-seed pairs.')

card('8.3', 'Where comfort is lost: method × scenario', level=2,
     question='In which fault scenarios do the methods differ on comfort, and where does no method help?',
     why='Averages hide where the gains come from. A per-scenario view shows whether our approach wins broadly or only in a few '
         'scenarios, and which scenarios are beyond any controller.',
     setup='Held-out primary cohort (realistic handover, reference house), mean comfort violation per episode for every '
           'scenario and method. Scenarios grouped by fault family.',
     read='Darker = more comfort violation (°C·h per episode; values above 25 are drawn at the top of the scale). Our approach is the '
          'outlined first column. Read along a row to compare methods on one scenario.')

code(r'''
order = [m for m in METHOD_ORDER]
cm = held_primary.groupby(['family', 'scenario', 'method'], observed=True).comfort_dh.mean().unstack()
cm = cm[[m for m in order if m in cm.columns]]
cm = cm.sort_index(level=0)
fig, ax = plt.subplots(figsize=(13, 0.33 * len(cm) + 2.2))
heat(ax, cm.clip(upper=25), cmap=SEQUENTIAL, vmin=0, vmax=25, fmt='{:.0f}', fontsize=6.8,
     xlabels=[mlabel(m) for m in cm.columns], ylabels=[s for _, s in cm.index], rotate=40)
for j, m in enumerate(cm.columns):
    ax.get_xticklabels()[j].set_color(mcolor(m) if m != 'full_robust' else '#B4561E')
ax.get_xticklabels()[0].set_fontweight('bold')
ax.add_patch(plt.Rectangle((-.5, -.5), 1, len(cm), fill=False, edgecolor=OURS, linewidth=2, zorder=5))
families = [f for f, _ in cm.index]
start = 0
for k in range(1, len(families) + 1):
    if k == len(families) or families[k] != families[start]:
        if k < len(families):
            ax.axhline(k - .5, color=INK, linewidth=1)
        ax.text(len(cm.columns) - .3, (start + k - 1) / 2, f'  {families[start]}', va='center', ha='left', fontsize=7.6, color=MUTED)
        start = k
ax.set_title('Comfort violation per episode (°C·h) by scenario and method, held-out realistic handover cohort', pad=10)
number = save(fig, 'comfort_by_scenario'); plt.show()
caption(number, 'Mean comfort violation (°C·h per episode, capped at 25 for the colour) by scenario (rows, grouped by fault '
        'family) and method (columns), held-out primary cohort.')
''')

outcome(key='The comfort advantage is concentrated in the **heating scenarios**: full heating loss, the cascading heating-then-EV '
            'fault and simultaneous heating + EV faults cost about 22 °C·h per episode for the methods that plan as if the house '
            'were healthy, against about 5 for our approach. In the battery, EV, PV and cooling rows the methods differ little.',
        interpretation='A heating fault is where planning for the fault matters: a planner that assumes full heating capacity '
                       'under-heats for the rest of the episode. Methods that keep a fault model (our approach, its variants, the '
                       'Bayesian diagnoser, EECL on these rows) avoid it; the adaptive model mostly does. EECL pays instead in the '
                       'battery and EV rows (about 8 vs 4 °C·h), consistent with its false alarms, and the rule-based HEMS is '
                       'worst almost everywhere. The robust variant is the lightest column.',
        caveats='Descriptive; per-scenario means rest on 16 episodes (8 windows × 2 seeds).')

card('8.4', 'Adapted literature controllers: El Makroum et al. and LA-UPAHEM',
     question='How does our approach compare with two published HEMS controllers, adapted to this problem?',
     why='Examiners expect a comparison with prior work. Neither paper has a fault model, so this shows what a strong conventional '
         'controller achieves when faults occur.',
     setup='Each baseline runs only on the scenarios its paper covers (El Makroum et al.: EV scenarios; LA-UPAHEM: thermal comfort '
           'and preference update), paired with our approach on the same episodes: clean condition on all 10 development houses, '
           'realistic condition on the reference house. *Adapter fix (audit 2026-12-05, commit c920cdf):* LA-UPAHEM\'s storage '
           'requests near a full or empty battery made the gate hold its whole command in about half of its hours; the adapter '
           'now drops only the saturating storage part, as the paper\'s environment clips it, and all 1,920 LA-UPAHEM runs were '
           're-executed (pre-fix runs kept in `outputs/campaign/campaign_v3_la_upahem_pre_fix_20261205/`).',
     read='Advantage of our approach (right = ours better). Each row is one baseline in one condition.')

code(r'''
paper = frame[frame.study == 'paper_baselines']
rows = []
for method in ('el_makroum', 'la_upahem'):
    scen = set(paper[paper.method == method].scenario)
    for cond in ('clean', 'realistic'):
        own = paper[(paper.method == method) & (paper.condition == cond)]
        ref_studies = ['main', 'houses'] if cond == 'clean' else ['realistic']
        refs = frame[frame.study.isin(ref_studies) & (frame.condition == cond) & frame.scenario.isin(scen)
                     & (frame.method == 'full')]
        data = pd.concat([refs, own])
        for metric in ('verified_recovery', 'comfort_dh', 'cost', 'ev_shortfall_kwh'):
            sub = data[data.cohort == 'reactive, recoverable'] if metric in HIGHER_IS_BETTER else data
            r = advantage(sub, method, metric)
            if r:
                rows.append(dict(baseline=mlabel(method), condition=cond, **{k: v for k, v in r.items() if k != 'label'},
                                 label=f"{mlabel(method)} · {cond}" + (f" ({r['houses']} houses)" if r['houses'] > 1 else '')))
paper_table = pd.DataFrame(rows)
fig, axes = plt.subplots(1, 4, figsize=(16, 2.9), sharey=True, gridspec_kw=dict(wspace=0.3))
for ax, (metric, title, unit) in zip(axes, (('verified_recovery', 'Recovery', 'share'), ('comfort_dh', 'Comfort', '°C·h'),
                                            ('cost', 'Energy cost', 'cost units'), ('ev_shortfall_kwh', 'EV shortfall', 'kWh'))):
    sub = paper_table[paper_table.metric == metric]
    order = [l for l in sorted(set(paper_table.label))]
    sub = sub.set_index('label').reindex(order).reset_index()
    forest(ax, sub.dropna(subset=['estimate']), color=CONVENTIONAL, annotate=False, left_text='baseline better',
           right_text='ours better', xlabel=unit)
    ax.set_title(title)
panel_labels(axes)
number = save(fig, 'literature_baselines'); plt.show()
caption(number, 'Advantage of our approach over the two adapted literature controllers, on the scenarios each paper covers '
        '(development).')
print('Physical-gate holds per run (18 controlled hours):',
      paper.groupby(['method', 'condition'])['gate_blocked_physical'].mean().round(2).to_dict())
paper_table[['baseline', 'condition', 'metric', 'houses', 'pairs', 'ours_mean', 'comparator_mean', 'estimate', 'ci_low', 'ci_high']].round(3)
''')

outcome(key='**El Makroum et al.** recovers 9% of recoverable EV episodes against 100% for our approach (−0.91, CI −0.97 to '
            '−0.85, 10 houses). **LA-UPAHEM** recovers 10% (−0.84, CI −0.91 to −0.77) with 74.4 °C·h of comfort violation (+72.7 vs '
            'ours). Both are cheaper; for LA-UPAHEM the saving\'s interval includes zero.',
        interpretation='Both papers address different problems (EV scheduling; preference adaptation) and neither models faults, so '
                       'their poor recovery is expected and is **not a criticism of the original methods**. The comparison shows '
                       'what a fault-agnostic controller achieves on this contract. LA-UPAHEM\'s actors under-heat and under-cool, '
                       'as their calibration-window comfort already showed (Appendix A). Before the adapter fix the gate held '
                       'LA-UPAHEM idle in 8.9 of 18 hours, which produced an artificial EV shortfall and "saving"; after it, holds '
                       'are 0.0 per run (0.06 realistic).',
        caveats='The numbers reflect the adaptation to this contract, 72-h episodes and scripted role answers as much as the methods '
                'themselves; see `docs/research/LA_UPAHEM_ADAPTATION.md`, `EL_MAKROUM_ADAPTATION.md` and `BASELINE_FIDELITY.md`. '
                'No oracle labels exist for the baselines on the nine non-reference houses under the realistic condition.')

card('8.5', 'Direct LLM scheduling versus the LLM inside our workflow',
     question='With the same live model and the same information, is it better to let the LLM schedule the home directly, or to '
              'let it choose among Twin-ranked candidates inside our workflow?',
     why='The obvious alternative to our architecture is "just ask the LLM". This isolates the value of the workflow around the '
         'model.',
     setup='Live gpt-6-luna, 40 clean handover episodes (reference house, development windows). *Direct:* each hour the model '
           'receives the contract, observed state, tariff, PV and load forecasts, the diagnosis and the Twin\'s predicted '
           'temperature for seven HVAC levels, and returns HVAC, battery and EV commands (`controllers/direct_home.py`, prompt '
           '`direct-home-v1`). *Workflow* arms are the live H1 runs of the same episodes. All arms pass the same independent gate.',
     read='One bar per arm, coloured by role; our approach in vermillion.')

code(r'''
p87 = json.loads((DATA / 'live_p87_gpt-6-luna.json').read_text())
arms = pd.DataFrame(p87['arms']).T
ARM_NAME = {'direct_llm': 'LLM schedules directly', 'diagnosis_free': 'Workflow without diagnosis', 'full': 'LLM inside our workflow'}
ARM_COLOR = {'direct_llm': CONVENTIONAL, 'diagnosis_free': ABLATED, 'full': OURS}
order = ['direct_llm', 'diagnosis_free', 'full']
fig, axes = plt.subplots(1, 4, figsize=(15.5, 2.6), sharey=True, gridspec_kw=dict(wspace=0.12))
for ax, (col, title, fmt) in zip(axes, (('verified_recovery', 'Verified recovery (↑)', '{:.2f}'),
                                        ('comfort_dh', 'Comfort violation, °C·h (↓)', '{:.1f}'),
                                        ('fallback_intervals', 'Fallback hours per episode (↓)', '{:.1f}'),
                                        ('tokens', 'Tokens per episode (thousands)', '{:.1f}'))):
    vals = arms.loc[order, col].astype(float) / (1000 if col == 'tokens' else 1)
    ax.barh([ARM_NAME[a] for a in order], vals, color=[ARM_COLOR[a] for a in order], height=.6)
    for yi, v in enumerate(vals):
        ax.text(v, yi, ' ' + fmt.format(v), va='center', fontsize=8)
    ax.set_xlim(0, vals.max() * 1.3)
    ax.set_title(title); ax.grid(axis='y', visible=False)
axes[0].invert_yaxis()
axes[0].get_yticklabels()[-1].set_color(OURS); axes[0].get_yticklabels()[-1].set_fontweight('bold')
panel_labels(axes)
number = save(fig, 'direct_llm'); plt.show()
d = p87['full_minus_direct']
caption(number, f"Same live model (gpt-6-luna), same 40 episodes. Workflow − direct verified recovery {d['estimate']:+.3f} "
        f"(95% CI {d['ci95'][0]:+.3f} to {d['ci95'][1]:+.3f}, {d['pairs']} paired recoverable episodes).")
arms.rename(index=ARM_NAME)[['episodes', 'verified_recovery', 'comfort_dh', 'cost', 'ev_shortfall_kwh', 'fallback_intervals',
                             'model_calls', 'tokens', 'provider_seconds', 'invalid']].astype(float).round(3)
''')

outcome(key='Inside the workflow the model recovers **every** recoverable episode (1.00); scheduling directly it recovers **0.72** '
            '(+0.28, CI +0.13 to +0.44, 32 pairs), with more comfort violation (3.6 vs 2.0 °C·h) and more fallback hours (2.5 vs 1.0).',
        interpretation='Direct scheduling recovers about as often as the workflow *without diagnosis* (0.75). The gain therefore comes '
                       'from the diagnosis and the Twin-ranked candidates, **not from the language model\'s own scheduling ability**. '
                       'Direct scheduling is cheaper to run (about 13 instead of 24 calls per episode), but the LLM is better used '
                       'as a chooser among verified options than as a planner.',
        caveats='One model, one house, clean condition, development windows.')

card('8.6', 'The recommended configuration: ours + robust when uncertain',
     question='Across every cohort and condition, what does the robust variant (worst-case ranking while the diagnosis is uncertain) '
              'gain over our default workflow, and what does it cost?',
     why='The thesis should end with a configuration to recommend. The robust variant was the most consistent arm in development; '
         'the held-out data test whether that holds.',
     setup='Paired contrasts *robust − default* on the same episodes, reference house: development handover and onset cohorts '
           '(clean, realistic) and the held-out realistic handover and onset cohorts.',
     read='(a) Recovery gain of the robust variant (right = robust better). (b) Its extra cost (left = robust more expensive). '
          '(c) Comfort (right = robust better).')

code(r'''
robust_rows = []
for source, label, data in (('development', 'handover, clean', handover[handover.condition == 'clean']),
                            ('development', 'handover, realistic', handover[handover.condition == 'realistic']),
                            ('development', 'onset, clean', onset_cohort[onset_cohort.condition == 'clean']),
                            ('development', 'onset, realistic', onset_cohort[onset_cohort.condition == 'realistic']),
                            ('held-out', 'handover, realistic', held_primary),
                            ('held-out', 'onset, realistic', onset_held)):
    for metric in ('verified_recovery', 'cost', 'comfort_dh'):
        sub = data[data.cohort == 'reactive, recoverable'] if metric in HIGHER_IS_BETTER else data
        r = advantage(sub, 'full_robust', metric)
        if r:
            robust_rows.append(dict(source=source, label=f'{source}: {label}', metric=metric, estimate=-r['estimate'],
                                    ci_low=-r['ci_high'], ci_high=-r['ci_low'], ours=r['ours_mean'], robust=r['comparator_mean'],
                                    pairs=r['pairs']))
robust_table = pd.DataFrame(robust_rows)
fig, axes = plt.subplots(1, 3, figsize=(15.5, 3.4), sharey=True, gridspec_kw=dict(wspace=0.12))
for ax, (metric, title, unit) in zip(axes, (('verified_recovery', 'Recovery gain', 'robust − default (share)'),
                                            ('cost', 'Energy cost saved', 'default − robust (cost units)'),
                                            ('comfort_dh', 'Comfort violation avoided', 'default − robust (°C·h)'))):
    sub = robust_table[robust_table.metric == metric].reset_index(drop=True)
    forest(ax, sub, colors=[VARIANT if s == 'development' else '#B4561E' for s in sub.source], annotate=False,
           left_text='default better', right_text='robust better', xlabel=unit, fmt='{:+.2f}')
    ax.set_title(title)
panel_labels(axes)
number = save(fig, 'robust_variant'); plt.show()
caption(number, 'Robust-when-uncertain variant against the default workflow on the same episodes (light: development; dark: held-out).')
robust_table.pivot_table(index='label', columns='metric', values=['ours', 'robust', 'estimate'], sort=False).round(3)
''')

outcome(key='The robust variant recovers **98–100% in every cohort**, on development and held-out data, including the realistic '
            'onset cohort where the default fell to 0.83 in development (+0.17). It costs **+0.2 to +0.7** per episode more (+0.5 on '
            'held-out data) and avoids 0.1–1.4 °C·h of comfort violation.',
        interpretation='Planning for the worst plausible cause while the diagnosis is uncertain removes the one situation where the '
                       'default workflow was fragile (taking control at onset under noise). It is the recommended configuration '
                       'when recovery matters more than a small energy-cost premium. Its weakness is pure sensor noise, where '
                       'worst-case ranking over a noisy belief over-reacts (high-noise recovery 0.75 vs 0.91, Chapter 9).',
        caveats='The robust variant was not a pre-registered hypothesis; its held-out results are estimates.')
