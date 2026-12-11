# Chapter 2: H1, causal diagnosis vs diagnosis-free replanning. Exec'd by build_v2.py.
md(r'''
---
# Chapter 2 — H1: Does causal diagnosis improve recovery after faults?

**Hypothesis H1 (primary, confirmatory).** An agent that diagnoses the fault with the dynamic SCM and plans for the
diagnosed causes recovers the service contract more often than the same agent replanning as if the house were healthy
(*diagnosis-free*). Everything else in the loop, including the Twin, the LLM step and the safety gate, is identical.

The chapter starts with the pre-registered test, then shows how the effect behaves across outcomes, houses,
subgroups and a live LLM, and ends with the mechanism and the fault types where the effect is largest.
''')

card('2.1', 'The confirmatory test on held-out data',
     question='On unseen windows, does our approach restore more recoverable fault episodes than diagnosis-free replanning?',
     why='This is the single pre-registered primary test of the thesis; its verdict decides the central claim.',
     setup='Held-out campaign `heldout_v1`: reference house, 8 test windows × 2 seeds, realistic condition. Primary: handover '
           'cohort (141 recoverable episodes). Co-primary: onset cohort (191). Frozen rule: one-sided window-cluster bootstrap '
           'p < 0.05 (10,000 resamples).',
     read='(a) Recovery of each arm with 95% intervals. (b) The same paired difference computed inside each test window: '
          'one dot per window, sized by its number of recoverable episodes. If the effect came from one lucky window, '
          'the dots would scatter around zero.')

code(r'''
chapter(2)
held_onset = held[(held.study == 'realistic') & (held.condition == 'realistic') & (held.building == REFERENCE)]
cohorts = {'Handover cohort\n(primary)': held_primary, 'Onset cohort\n(co-primary)': held_onset}
fig, axes = plt.subplots(1, 2, figsize=(13, 4.3), gridspec_kw=dict(width_ratios=[1, 1.25], wspace=0.35))
ax = axes[0]
x = np.arange(len(cohorts))
for k, (name, data) in enumerate(cohorts.items()):
    rec = data[data.cohort == 'reactive, recoverable']
    t = per_method(rec, 'verified_recovery', ['full', 'diagnosis_free']).set_index('method')
    for off, m in ((-.18, 'full'), (.18, 'diagnosis_free')):
        r = t.loc[m]
        ax.bar(k + off, r.value, width=.34, color=mcolor(m), alpha=.95)
        ax.errorbar(k + off, r.value, yerr=[[r.value - r.ci_low], [r.ci_high - r.value]], color=INK, capsize=3, linewidth=1)
        ax.text(k + off, 0.03, f'{r.value:.0%}', ha='center', va='bottom', color='white', fontweight='bold', fontsize=9)
    key = 'H1' if k == 0 else 'H1_onset_co_primary'
    c = confirm[key]
    ax.annotate(f"+{c['estimate']*100:.1f} pts\np < 0.001", xy=(k, 1.02), ha='center', fontsize=8.5, color=OURS, fontweight='bold')
ax.set_xticks(x, list(cohorts)); ax.set_ylim(0, 1.17); ax.set_ylabel('verified recovery')
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}')); ax.grid(axis='x', visible=False)
ax.legend(handles=[Patch(color=OURS, label=mlabel('full')), Patch(color=ABLATED, label=mlabel('diagnosis_free'))],
          loc='upper center', bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=8)
ax.set_title('Recovery on the held-out test windows')
ax = axes[1]
for k, (name, data) in enumerate(cohorts.items()):
    d = paired(data[data.cohort == 'reactive, recoverable'], 'full', 'diagnosis_free', 'verified_recovery')
    per_window = d.groupby('window')['diff'].agg(['mean', 'size'])
    yy = np.full(len(per_window), 1 - k) + np.linspace(-.12, .12, len(per_window))
    ax.scatter(-per_window['mean'], yy, s=per_window['size'] * 6, color=OURS if k == 0 else VARIANT,
               edgecolor='white', linewidth=.8, zorder=3, alpha=.9)
    est = confirm['H1' if k == 0 else 'H1_onset_co_primary']
    ax.hlines(1 - k - .25, est['ci_low'], est['ci_high'], color=INK, linewidth=2)
    ax.plot(est['estimate'], 1 - k - .25, 'D', color=INK, markersize=6)
    positive = int((per_window['mean'] < 0).sum())
    ax.text(1.02, 1 - k, f"{positive} of {len(per_window)} windows favour ours\n{est['better']} episodes better, {est['worse']} worse",
            transform=ax.get_yaxis_transform(), va='center', fontsize=7.8)
ax.axvline(0, color='#7A7A7A', linewidth=1)
ax.axvspan(-1, 0, color=SHADE, zorder=0)
ax.set_xlim(-.35, .85); ax.set_ylim(-.55, 1.35)
ax.set_yticks([1, 0], [n.replace('\n', ' ') for n in cohorts]); ax.grid(axis='y', visible=False)
ax.set_xlabel('ours − diagnosis-free, verified recovery within one test window')
ax.set_title('The effect window by window')
panel_labels(axes)
number = save(fig, 'h1_heldout'); plt.show()
caption(number, '(a) Verified recovery with 95% window-cluster intervals on the held-out test. (b) Each dot is one test window '
        '(area ∝ recoverable episodes); the black diamond and bar are the pooled estimate and its 95% interval. "Better/worse" '
        'counts the paired episodes in which only one arm recovered.')
pd.DataFrame({k: {c: confirm[k][c] for c in ('n', 'windows', 'estimate', 'ci_low', 'ci_high', 'p_one_sided', 'better', 'worse', 'supported')}
              for k in ('H1', 'H1_onset_co_primary')}).T
''')

outcome(key='**H1 is supported.** Our approach restores **94.3%** of the 141 recoverable held-out episodes against **68.8%** for '
            'diagnosis-free replanning: **+25.5 points (95% CI +15.5 to +35.1, p < 0.001)**. The onset co-primary agrees: '
            '**+23.6 points (+19.2 to +28.7)**.',
        interpretation='The effect is large, comes from most test windows rather than one, and is lopsided at the episode level: '
                       'many episodes are recovered only by our approach and few only by diagnosis-free replanning. The development '
                       'preview (+22.8 points) predicted it well, so the development analysis was not over-fitted on this endpoint.',
        caveats='One house (the reference house) and 8 windows. The scripted LLM stand-in made the decisions; a live LLM is '
                'tested in 2.5 on development windows.')

card('2.2', 'H1 across outcomes: what the recovery gain costs',
     question='Does the recovery advantage come with better comfort, and at what energy cost?',
     why='A method could restore the contract by spending far more energy, or recover without reducing total comfort loss. '
         'Reporting all outcomes together shows the real trade-off.',
     setup='Paired advantage of our approach over diagnosis-free replanning on the handover cohort, reference house. Recovery '
           'uses recoverable episodes; comfort and cost use all fault episodes (recoverable and infeasible). Development rows use '
           'the 8 development windows; held-out rows come from the frozen analysis.',
     read='All panels are oriented so that right = better for our approach. A dot left of zero in the cost panel means our '
          'approach costs more.')

code(r'''
rows = []
for cond in ('clean', 'realistic'):
    part = handover[handover.condition == cond]
    faults_dev = part[part.cohort.isin(['reactive, recoverable', 'reactive, infeasible'])]
    rows.append(dict(source=f'development, {cond}', **advantage(part[part.cohort == 'reactive, recoverable'], 'diagnosis_free', 'verified_recovery')))
    for metric in ('comfort_dh', 'cost'):
        rows.append(dict(source=f'development, {cond}', **advantage(faults_dev, 'diagnosis_free', metric)))
rows.append(dict(source='held-out, realistic', metric='verified_recovery', estimate=confirm['H1']['estimate'],
                 ci_low=confirm['H1']['ci_low'], ci_high=confirm['H1']['ci_high'], pairs=confirm['H1']['n']))
for metric in ('comfort_dh', 'cost'):
    e = confirm['secondary_endpoints'][metric]   # reported as ours − diagnosis-free advantage in the frozen analysis
    sign = 1 if metric == 'comfort_dh' else 1
    rows.append(dict(source='held-out, realistic', metric=metric, estimate=sign * e['estimate'], ci_low=sign * e['ci_low'],
                     ci_high=sign * e['ci_high'], pairs=e['n']))
h1_outcomes = pd.DataFrame(rows)
h1_outcomes['label'] = h1_outcomes.source
SRC_COLOR = {'development, clean': VARIANT, 'development, realistic': OURS, 'held-out, realistic': INK}
fig, axes = plt.subplots(1, 3, figsize=(15, 3.2), gridspec_kw=dict(wspace=0.75))
for k, (ax, (metric, title, unit)) in enumerate(zip(axes, (('verified_recovery', 'Verified recovery', 'share of recoverable episodes'),
                                            ('comfort_dh', 'Comfort violation avoided', '°C·h per episode'),
                                            ('cost', 'Energy cost saved', 'cost units per episode')))):
    sub = h1_outcomes[h1_outcomes.metric == metric]
    forest(ax, sub, colors=SRC_COLOR, xlabel=unit, fmt='{:+.2f}', fontsize=8, ann_x=1.03)
    if k:
        ax.set_yticklabels([])
    ax.set_title(title)
panel_labels(axes)
number = save(fig, 'h1_outcomes'); plt.show()
caption(number, 'Advantage of our approach over diagnosis-free replanning on three outcomes, handover cohort, reference house. '
        'Held-out comfort and cost are the frozen secondary endpoints (all fault episodes). The cost panel shows the price of the '
        'comfort and recovery gain.')
h1_outcomes[['source', 'metric', 'estimate', 'ci_low', 'ci_high', 'pairs']].round(3)
''')

outcome(key='Our approach recovers more **and** loses less comfort (held-out: **3.5 °C·h less** violation per fault episode, '
            'CI 2.5 to 4.6), but it **costs about 0.46 more** per episode (CI 0.30 to 0.65).',
        interpretation='Diagnosis-free replanning is cheaper because it does less: it does not compensate for the lost capacity. '
                       'The extra energy is the price of keeping the contract. The same trade-off appears in development, clean and '
                       'realistic, so it is a property of the method, not of the test windows.',
        caveats='Cost is terminal-adjusted (stored energy credited at the end of the episode), as specified in the protocol.')

card('2.3', 'Generalisation across houses and climates',
     question='Does the H1 effect hold beyond the reference house?',
     why='A method tuned on one building can exploit its quirks. Other houses and climates test whether the effect is '
         'a property of the method.',
     setup='Realistic handover cohort. Development: the 10 development houses (reference + 9), per-house window-cluster '
           'intervals and a pooled two-stage bootstrap (houses, then windows). Held-out: the reference house and the three '
           'locked test houses (one per climate) on the test windows; these are estimates, not confirmatory tests.',
     read='One row per house, grouped by climate; filled = interval excludes zero. Pooled estimates are at the bottom of each panel.')

code(r'''
all_houses = frame[frame.study == 'handover_v3']
climate_of = pd.concat([frame, held]).drop_duplicates('building').set_index('building')['climate']
rows = []
for building, part in all_houses[(all_houses.condition == 'realistic') & (all_houses.cohort == 'reactive, recoverable')].groupby('building'):
    r = advantage(part, 'diagnosis_free', 'verified_recovery')
    if r:
        rows.append(dict(house=building.split('-')[-1], climate=climate_of.get(building), **r))
dev_houses = pd.DataFrame(rows).sort_values(['climate', 'estimate']).reset_index(drop=True)
pooled_dev = advantage(all_houses[(all_houses.condition == 'realistic') & (all_houses.cohort == 'reactive, recoverable')],
                       'diagnosis_free', 'verified_recovery')
gen = confirm['generalisation']
held_rows = [dict(house=h.split('-')[-1], climate=climate_of.get(h), estimate=v['estimate'], ci_low=v['ci_low'],
                  ci_high=v['ci_high'], pairs=v['n']) for h, v in gen['per_house_realistic'].items()]
held_houses = pd.DataFrame(held_rows).sort_values('climate').reset_index(drop=True)
CLIMATE_COLOR = {'mild (CA)': OURS, 'heating-dominated (VT)': DIAGNOSER, 'cooling-dominated (TX)': '#E69F00'}
fig, axes = plt.subplots(1, 2, figsize=(15, 5.2), gridspec_kw=dict(width_ratios=[1.35, 1], wspace=1.0))
for ax, table, pooled, title in ((axes[0], dev_houses, dict(estimate=pooled_dev['estimate'], ci_low=pooled_dev['ci_low'], ci_high=pooled_dev['ci_high']),
                                  'Development: 10 houses'),
                                 (axes[1], held_houses, gen['all_houses_realistic'], 'Held-out: reference + 3 test houses')):
    t = table.copy()
    t['label'] = [f"{h}{' (ref.)' if h == REFERENCE.split('-')[-1] else ''} · {c}" for h, c in zip(t.house, t.climate)]
    t['color'] = t.climate.map(CLIMATE_COLOR)
    t = pd.concat([t, pd.DataFrame([dict(label='POOLED (two-stage bootstrap)', estimate=pooled['estimate'],
                                         ci_low=pooled['ci_low'], ci_high=pooled['ci_high'], color=INK)])], ignore_index=True)
    forest(ax, t, colors=list(t.color), fmt='{:+.2f}', xlabel='ours − diagnosis-free, verified recovery', fontsize=7.8)
    ax.axhline(0.5, color='#BDBDBD', linewidth=.8)
    ax.set_title(title)
axes[0].legend(handles=[Patch(color=c, label=k) for k, c in CLIMATE_COLOR.items()], loc='lower right', fontsize=7.5)
panel_labels(axes)
number = save(fig, 'h1_houses'); plt.show()
caption(number, 'H1 per house under the realistic condition. Colour = climate. (a) Development houses, window-cluster interval per '
        'house; (b) held-out windows on the reference house and the three locked test houses. The pooled rows resample houses, '
        'then windows.')
display(dev_houses[['house', 'climate', 'estimate', 'ci_low', 'ci_high', 'pairs']].round(3))
held_houses.round(3)
''')

outcome(key='The direction is the same in every house: pooled **+0.14** over the 10 development houses and **+0.19** '
            '(CI +0.10 to +0.27) over the four held-out houses.',
        interpretation='The size of the effect depends on how badly diagnosis-free replanning does in a given climate. It is largest '
                       'in the heating-dominated Vermont houses, where heating faults are costly, and smallest in the hot Texas house, '
                       'where diagnosis-free replanning already recovers most of the few recoverable episodes. Climate changes how '
                       'much is at stake, not which method wins.',
        caveats='The Texas test house has only 67 recoverable episodes in 3 windows, and its interval touches zero. The four-house '
                'pooled interval resamples only four houses.')

card('2.4', 'Subgroups: houses already out of contract at handover',
     question='Is the advantage confined to easy episodes in which the house is still within its contract at handover?',
     why='Under realistic sensing, most handover episodes already violate the contract when control is handed over, so the '
         'primary endpoint is mostly a test of recovering from an existing violation.',
     setup='Development handover cohort, reference house, split by `violating_at_handover` (recorded, never used to select '
           'episodes).',
     read='Rows: condition × subgroup, with the number of paired recoverable episodes.')

code(r'''
rows = []
for cond in ('realistic', 'clean'):
    for subgroup, value in (('already violating', 1.), ('not yet violating', 0.)):
        part = handover[(handover.condition == cond) & (handover.cohort == 'reactive, recoverable') & (handover.violating_at_handover == value)]
        r = advantage(part, 'diagnosis_free', 'verified_recovery')
        if r:
            rows.append(dict(condition=cond, subgroup=subgroup, **r))
subgroups = pd.DataFrame(rows)
subgroups['label'] = [f'{c} · {g}  (n={n})' for c, g, n in zip(subgroups.condition, subgroups.subgroup, subgroups.pairs)]
fig, ax = plt.subplots(figsize=(9.5, 2.9))
fig.subplots_adjust(right=0.62)
forest(ax, subgroups, colors=[OURS if c == 'realistic' else VARIANT for c in subgroups.condition],
       xlabel='ours − diagnosis-free, verified recovery')
ax.set_title('H1 by state of the house at handover (development)')
number = save(fig, 'h1_subgroups'); plt.show()
caption(number, 'Advantage of our approach in each subgroup. Vermillion: realistic condition; light: clean condition.')
subgroups[['condition', 'subgroup', 'pairs', 'ours_mean', 'comparator_mean', 'estimate', 'ci_low', 'ci_high']].round(3)
''')

outcome(key='The advantage holds for houses that are **already out of contract** at handover (realistic: 98.5% vs 74.6%), '
            'not only for easy episodes.',
        interpretation='The causal workflow is a recovery mechanism, not only a prevention mechanism: it brings a house that is '
                       'already violating its contract back into it more often.',
        caveats='The "not yet violating" realistic subgroup has only 25 episodes concentrated in few windows; its interval is '
                'degenerate and should not be read as precise.')

card('2.5', 'Replication with a live LLM',
     question='Does the H1 effect survive when a real LLM, not the scripted stand-in, makes the decisions?',
     why='The campaigns use a scripted stand-in at the LLM decision points. If the effect depended on that stand-in, it would '
         'not transfer to a deployed system.',
     setup='`gpt-6-luna` drives both arms (ours and diagnosis-free) on all 40 clean handover episodes of the reference house '
           '(development windows, 80 runs, hierarchical topology). Runs are scored with the campaign scorer; the scripted runs of '
           'the same episodes are shown alongside.',
     read='Each panel compares the live model (dark) with the scripted stand-in on the same episodes (light).')

code(r'''
lh = pd.read_csv(DATA / 'live_h1_gpt-6-luna_hierarchical.csv')
lh['window'] = 'development:' + lh['start'].astype(str)
lh['building'] = lh['building'].fillna(REFERENCE)
rows = []
for metric, cohort in (('restored', 'reactive, recoverable'), ('comfort_dh', None), ('cost', None)):
    part = lh if cohort is None else lh[lh.cohort == cohort]
    keys = ('building', 'window', 'seed', 'scenario')
    for source, data in (('live gpt-6-luna', part), ('scripted, same episodes', part.assign(**{metric: part[f'scripted_{metric}']}))):
        d = paired(data, 'full', 'diagnosis_free', metric, keys=keys)
        mean, low, high = cluster_bootstrap(d)
        sign = -1 if metric == 'restored' else 1
        lo, hi = sorted((sign * low, sign * high))
        rows.append(dict(label=source, metric=metric, estimate=sign * mean, ci_low=lo, ci_high=hi, pairs=len(d)))
live_h1_table = pd.DataFrame(rows)
fig, axes = plt.subplots(1, 3, figsize=(15, 2.4), gridspec_kw=dict(wspace=0.75))
for k, (ax, (metric, title)) in enumerate(zip(axes, (('restored', 'Verified recovery'), ('comfort_dh', 'Comfort violation avoided (°C·h)'),
                                      ('cost', 'Energy cost saved')))):
    forest(ax, live_h1_table[live_h1_table.metric == metric], colors={'live gpt-6-luna': OURS, 'scripted, same episodes': VARIANT},
           fmt='{:+.2f}', fontsize=8)
    if k:
        ax.set_yticklabels([])
    ax.set_title(title)
panel_labels(axes)
number = save(fig, 'h1_live'); plt.show()
agree = lh.dropna(subset=['restored', 'scripted_restored'])
caption(number, f"Advantage of our approach over diagnosis-free replanning with a live LLM in both arms. Live and scripted runs "
        f"agree on verified recovery in {(agree['restored'] == agree['scripted_restored']).mean():.0%} of {len(agree)} runs.")
live_h1_table.round(3)
''')

outcome(key='With a live LLM in both arms, our approach recovers **+25 points** more (CI +13 to +34), identical to the scripted '
            'stand-in on the same episodes; live and scripted runs agree on recovery in every run.',
        interpretation='The H1 effect is not an artefact of the scripted stand-in. The live model makes the same choices where it '
                       'matters, so the confirmatory result is informative about a deployed LLM agent.',
        caveats='One model, one house, the clean condition and 40 development episodes. A held-out live replication was not run.')

card('2.6', 'Mechanism: what the agent does differently after a fault',
     question='How does our approach keep the house in contract when diagnosis-free replanning does not?',
     why='Averages hide behaviour. Single episodes show the mechanism behind the effect.',
     setup='Four illustrative episodes from the development onset cohort (one window and seed each): two heating-capacity losses, an '
           'EV-charger fault and a cascade (heating, then EV 4 h later). Methods: ours, diagnosis-free, adaptive model and the '
           'rule-based HEMS.',
     read='Shaded band: the comfort contract (or the EV target). Red line: fault onset. Our approach is the thick vermillion line.')

code(r'''
traj = pd.DataFrame(extras['trajectories'])
def get(study, scenario, method, condition='clean'):
    sub = traj[(traj.study == study) & (traj.scenario == scenario) & (traj.method == method) & (traj.condition == condition)]
    return sub.iloc[0] if len(sub) else None
panels = [('main', 'heating_capacity_065', 'clean', 'temperature', 'Heating capacity −35% (winter), clean', 'indoor temperature, °C'),
          ('realistic', 'heating_capacity', 'realistic', 'temperature', 'Heating capacity −50% (winter), realistic', 'indoor temperature, °C'),
          ('main', 'ev_power', 'clean', 'ev_soc', 'EV charger −50% (summer), clean', 'EV state of charge, %'),
          ('main', 'sequential_heating_then_ev', 'clean', 'temperature', 'Cascade: heating −50%, then EV −50% at +4 h', 'indoor temperature, °C')]
TRAJ = [('full', OURS, 2.8), ('diagnosis_free', ABLATED, 1.6), ('adaptive_model', DIAGNOSER, 1.4), ('rule_based', CONVENTIONAL, 1.4)]
fig, axes = plt.subplots(2, 2, figsize=(13, 7.4), gridspec_kw=dict(hspace=.45, wspace=.2))
for ax, (study, scenario, condition, field, title, unit) in zip(axes.ravel(), panels):
    reference = get(study, scenario, 'full', condition)
    if reference is None:
        ax.set_visible(False); continue
    if field == 'temperature':
        ax.axhspan(reference['contract']['comfort_low_c'], reference['contract']['comfort_high_c'], color='#E3F1E8', zorder=0)
        ax.text(0.5, reference['contract']['comfort_high_c'], ' comfort band', va='bottom', fontsize=7.2, color=ABLATED)
    for method, color, lw in TRAJ:
        r = get(study, scenario, method, condition)
        if r is None:
            continue
        pts = [x for x in r['rows'] if field != 'ev_soc' or x['ev_connected']]
        ax.plot([x['local'] + 1 for x in pts], [x[field] * (100 if field == 'ev_soc' else 1) for x in pts],
                color=color, linewidth=lw, label=mlabel(method), zorder=4 if method == 'full' else 3)
    if field == 'ev_soc':
        target = reference['contract']['ev_target_soc'] * 100
        ax.axhline(target, color=ABLATED, linewidth=1.2, linestyle='--')
        ax.text(0.5, target, ' EV target', va='bottom', fontsize=7.2, color=ABLATED)
    ax.axvline(reference['onset'], color='#B00020', linewidth=1.2)
    ax.text(reference['onset'], ax.get_ylim()[1], ' fault', color='#B00020', fontsize=7.5, va='top')
    ax.axvspan(0, 14, color='#F4F4F4', zorder=0)
    ax.set_title(title); ax.set_xlabel('local hour'); ax.set_ylabel(unit); ax.set_xlim(0, 32)
handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, labels, loc='lower center', ncol=4, bbox_to_anchor=(0.5, -0.01))
panel_labels(axes)
number = save(fig, 'h1_trajectories'); plt.show()
caption(number, 'Single illustrative episodes (not evidence on their own). Grey background: warm-up hours before control starts.')
''')

outcome(key='After a heating fault our approach keeps the house **2–3 °C warmer** than diagnosis-free replanning and the '
            'rule-based HEMS; in the cascade its advantage appears once the second fault arrives and the diagnosis moves to the joint cause.',
        interpretation='Diagnosis-free replanning keeps asking a broken heater for its nominal output and under-heats; our approach '
                       'plans for the reduced capacity and starts heating earlier and harder. With half the heating capacity no method '
                       'can return to the band, which is why such episodes count as *infeasible* for recovery but still separate the '
                       'methods on comfort. In the EV episode the rule-based controller charges first but stalls below the target, '
                       'while both planners reach it near the deadline.',
        caveats='Chosen to illustrate the mechanism; the averages are in 2.1–2.3.')

card('2.7', 'Where the benefit is largest: fault types',
     question='For which kinds of faults does causal diagnosis matter most?',
     why='The thesis motivates causal diagnosis with multiple and sequential faults, where a single-cause or no-cause view '
         'goes wrong. The effect should be largest there.',
     setup='Verified recovery by fault family, handover cohort, reference house: development windows and the existing held-out '
           'runs (descriptive tables computed from the confirmatory campaign; no new hypothesis).',
     read='Each row is a fault family; the line joins diagnosis-free (green) to our approach (vermillion). A long line to the right '
          'is a large advantage. The robust variant and the Bayesian diagnoser are shown as small markers for reference.')

code(r'''
p83 = json.loads((DATA / 'heldout_p82_p83.json').read_text())['p83']
FAMS = ['equipment, catalogue', 'equipment, off-catalogue severity', 'simultaneous, catalogue', 'cascading, catalogue',
        'intermittent, catalogue']
fig, axes = plt.subplots(1, 2, figsize=(15, 3.8), sharey=True, gridspec_kw=dict(wspace=0.32))
dev_fam = {}
for cond in ('realistic',):
    part = handover[(handover.condition == cond) & (handover.cohort == 'reactive, recoverable')]
    dev_fam = part.groupby(['family', 'method'], observed=True).verified_recovery.mean().unstack()
for ax, (title, table) in zip(axes, (('Development (handover, realistic)', {f: dev_fam.loc[f].to_dict() for f in FAMS if f in dev_fam.index}),
                                     ('Held-out (handover, realistic)', p83['handover_v3 / realistic']))):
    y = np.arange(len(FAMS))[::-1]
    for yi, fam in zip(y, FAMS):
        v = table.get(fam)
        if not v:
            continue
        a, b = v['diagnosis_free'], v['full']
        ax.annotate('', xy=(b, yi), xytext=(a, yi), arrowprops=dict(arrowstyle='-|>', color=OURS if b > a else MUTED, lw=1.6))
        ax.plot(a, yi, 'o', color=ABLATED, markersize=8, zorder=4)
        ax.plot(b, yi, 'o', color=OURS, markersize=9, zorder=5)
        ax.plot(v['full_robust'], yi + .22, 'v', color=VARIANT, markersize=6)
        ax.plot(v['bayesian_diagnosis'], yi - .22, '^', color=DIAGNOSER, markersize=6)
        ax.text(1.02, yi, f"{b - a:+.2f}" + (f"  (n={v['episodes']})" if 'episodes' in v else ''), transform=ax.get_yaxis_transform(),
                va='center', fontsize=8, color=OURS if b - a > 0.05 else INK, fontweight='bold' if b - a > 0.3 else 'normal')
    ax.set_yticks(y, FAMS); ax.set_xlim(0, 1.05); ax.grid(axis='y', visible=False)
    ax.set_xlabel('verified recovery'); ax.set_title(title)
axes[1].legend(handles=[Line2D([], [], marker='o', color=ABLATED, linestyle='', label='Diagnosis-free'),
                        Line2D([], [], marker='o', color=OURS, linestyle='', label='Ours'),
                        Line2D([], [], marker='v', color=VARIANT, linestyle='', label='Ours + robust'),
                        Line2D([], [], marker='^', color=DIAGNOSER, linestyle='', label='Bayesian diagnosis')],
               loc='lower left', fontsize=7.5)
panel_labels(axes)
number = save(fig, 'h1_fault_families'); plt.show()
caption(number, 'Recovery of diagnosis-free replanning (green) and our approach (vermillion) by fault family; the number at the right '
        'is the difference. Development uses the reference house\'s development windows, held-out the test windows.')
rows = []
for key, table in p83.items():
    for fam, v in table.items():
        rows.append(dict(cohort=key, family=fam, episodes=v['episodes'], ours=v['full'], ours_robust=v['full_robust'],
                         diagnosis_free=v['diagnosis_free'], bayesian=v['bayesian_diagnosis'],
                         difference=v.get('full_minus_diagnosis_free'), ci_low=(v.get('ci95') or [None])[0],
                         ci_high=(v.get('ci95') or [None, None])[1]))
pd.DataFrame(rows).set_index(['cohort', 'family']).astype(float).round(3)
''')

outcome(key='The advantage grows with the complexity of the fault: about **+0.15** for single catalogue faults, **+0.34** for '
            'simultaneous and **+0.74** for cascading faults on held-out windows (realistic); intermittent faults show no advantage.',
        interpretation='Diagnosis-free replanning collapses exactly where several causes act together or one follows another: it '
                       'recovers about a quarter of cascading-fault episodes, our approach all or almost all. For intermittent faults '
                       'reacting can be worse than ignoring a fault that comes and goes, and diagnosis-free replanning does as well.',
        caveats='Family-level cells have few episodes (35–68 for simultaneous, cascading and intermittent faults on held-out data) '
                'and are descriptive.')

card('2.8', 'Faults outside the catalogue: abstaining is the right answer',
     question='When the fault is not one of the modelled causes (a biased temperature sensor), does the diagnoser abstain '
              'instead of blaming equipment?',
     why='A causal diagnoser that forces every symptom onto a known equipment fault would trigger wrong corrective actions.',
     setup='Development onset cohort, post-onset hours of the `temperature_sensor_bias` scenario. *Withheld* = the diagnoser '
           'abstains or answers *unknown*; *named equipment* = it attributes the symptoms to an equipment fault.',
     read='Horizontal stacked bars: share of hours withheld (good) versus named as an equipment fault (wrong).')

code(r'''
sensor = diag[(diag.scenario == 'temperature_sensor_bias') & diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')
              & diag.study.isin(['main', 'realistic'])]
status = (sensor.assign(named=lambda d: d.emitted & ~d.correct_or_withheld)
          .groupby(['condition', 'method']).agg(hours=('local', 'size'), withheld=('correct_or_withheld', 'mean'),
                                                named_equipment_fault=('named', 'mean')))
fig, axes = plt.subplots(1, 2, figsize=(13, 3.0), sharey=True, gridspec_kw=dict(wspace=.08))
for ax, cond in zip(axes, ('clean', 'realistic')):
    t = status.xs(cond).reindex([m for m in DIAGNOSER_ORDER if m in status.xs(cond).index])
    y = np.arange(len(t))[::-1]
    ax.barh(y, t.withheld, color=[OURS if m == 'full' else DIAGNOSER for m in t.index], height=.6, label='withheld (correct)')
    ax.barh(y, t.named_equipment_fault, left=t.withheld, color='#E6E6E6', height=.6, label='named an equipment fault (wrong)')
    for yi, v in zip(y, t.withheld):
        ax.text(v - .01, yi, f'{v:.0%}', ha='right', va='center', color='white', fontsize=8, fontweight='bold')
    ax.set_yticks(y, [DIAGNOSER_LABEL[m] for m in t.index]); ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
    ax.grid(axis='y', visible=False); ax.set_title(f'Temperature-sensor bias, {cond}')
axes[1].legend(loc='lower left', fontsize=7.5, bbox_to_anchor=(0, -0.45), ncol=2)
panel_labels(axes)
number = save(fig, 'h1_out_of_catalogue'); plt.show()
caption(number, 'Share of post-onset hours in which each diagnoser withholds a cause for an out-of-catalogue sensor fault.')
status.rename(index=DIAGNOSER_LABEL, level=1).round(3)
''')

outcome(key='The SCM withholds a cause in most hours of the out-of-catalogue sensor fault, while the EECL reference diagnoser '
            'blames equipment in almost every hour.',
        interpretation='Abstention is the designed behaviour for faults the model does not represent: the workflow then plans over '
                       'the remaining uncertainty instead of "repairing" equipment that is not broken. This is also why the SCM\'s '
                       'low coverage under noise (Chapter 3) does not translate into wrong actions.',
        caveats='One out-of-catalogue scenario; other unmodelled faults may behave differently.')
