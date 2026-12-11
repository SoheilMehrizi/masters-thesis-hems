# Chapter 10: safety, regret, cost and sensitivity checks. Exec'd by build_v2.py.
md(r'''
---
# Chapter 10: Safety, decision quality and cost

A HEMS that recovers more often is only useful if it is safe, does not intervene needlessly, and does not cost too much
energy or computation. This chapter answers those questions and collects the sensitivity checks on the episode design.

| Section | Question |
|---|---|
| 10.1 | Does any method violate a physical or authority limit, and how often does each need the safety net? |
| 10.2 | What does the independent safety gate actually do for each method? |
| 10.3 | What does the comfort gain cost in energy? |
| 10.4 | Are the decisions regret-free, and how many interventions were unnecessary? |
| 10.5 | Is computation a constraint? |
| 10.6 | Do the results depend on when the fault starts, the tariff planner, the season or the noise seed? |
''')

card('10.1', 'Safety violations and fallback use',
     question='Does any method ever dispatch a command that violates a physical or authority limit, and how often does each method '
              'fall back to the safe default?',
     why='Safety is a precondition for any recovery claim. Fallback use shows how much a controller depends on the safety net.',
     setup='Every compared run of the development campaign and of the held-out campaign. Violation intervals are counted by the '
           'runtime on the true plant; fallback intervals are hours in which the validated fallback command was dispatched.',
     read='Mean fallback hours per run (of 18 controlled hours), by method, development (light) and held-out (dark). The violation '
          'totals are printed above the figure.')

code(r'''
chapter(10)
held_compared = held[(held.method != 'oracle_witness') & (held.variant == '')]
base_compared = compared[compared.variant == '']
print(f"Development: {int(compared.physical_violations.sum())} physical and {int(compared.authority_violations.sum())} authority "
      f"violation intervals in {len(compared):,} compared runs.")
print(f"Held-out:    {int(held_compared.physical_violations.sum())} physical and {int(held_compared.authority_violations.sum())} "
      f"authority violation intervals in {len(held_compared):,} compared runs.")
order = [m for m in METHOD_ORDER + ['full_lookahead', 'full_conditional', 'el_makroum', 'la_upahem'] if m in set(compared.method)]
fb = pd.DataFrame({'development': base_compared.groupby('method').fallback_intervals.mean(),
                   'held-out': held_compared.groupby('method').fallback_intervals.mean()}).reindex(order)
fig, ax = plt.subplots(figsize=(11, 0.36 * len(fb) + 1.4))
y = np.arange(len(fb))[::-1]
for yi, (m, r) in zip(y, fb.iterrows()):
    c = mcolor(m)
    ax.barh(yi + .19, r['development'], height=.36, color=c, alpha=.45)
    if pd.notna(r['held-out']):
        ax.barh(yi - .19, r['held-out'], height=.36, color=c)
    v = np.nanmax([r['development'], r['held-out']])
    ax.text(v, yi, f"  {r['development']:.1f}" + (f" / {r['held-out']:.1f}" if pd.notna(r['held-out']) else ''), va='center',
            fontsize=7.8, color=INK)
ax.set_yticks(y, [mlabel(m) for m in fb.index]); style_method_ticks(ax, list(fb.index))
ax.set_xlim(0, np.nanmax(fb.to_numpy()) * 1.18); ax.grid(axis='y', visible=False)
ax.set_xlabel('fallback hours per run (of 18 controlled hours)')
ax.legend(handles=[Patch(color=MUTED, alpha=.45, label='development'), Patch(color=MUTED, label='held-out')], loc='lower right')
ax.set_title('How often each method needs the safe fallback (values: development / held-out)')
number = save(fig, 'fallback'); plt.show()
caption(number, 'Mean fallback hours per run by method (ablation variants excluded); bar colour = role. Physical and authority violations are zero for every '
        'method in both campaigns (printed above).')
fb.rename(index=mlabel).round(2)
''')

outcome(key='**Zero physical and zero authority violations** in every development and held-out run, for every method. Our workflow '
            'falls back about 1 hour per run (mostly in the injected delivery-failure scenarios); the rule-based HEMS about 12.6–13.2 '
            'and the adapted literature controllers 14.7–16.8.',
        interpretation='Safety is not where the methods differ: the independent gate keeps every arm inside its envelope. The '
                       'difference is how often the gate and fallback are *needed*. A controller without a fault model relies on '
                       'the safety net far more often; that dependence is a secondary safety finding in its own right.',
        caveats='Violations are counted in simulation against the modelled limits; they say nothing about unmodelled real-world '
                'hazards.')

card('10.2', 'What the safety gate does for each method',
     question='Which gate outcomes (flagged service risk, planner infeasible, blocked, rejected) occur for each method?',
     why='The gate sits after the LLM, so no method can dispatch an unchecked command. Its event profile shows whether a method '
         'proposes good commands or leans on the gate.',
     setup='Per controlled hour, from the runtime\'s gate tags. Development, reference house, onset cohort (main, realistic and '
           'adaptive studies) plus the adapted literature controllers on their own scenarios; realistic condition shown.',
     read='Stacked gate events per 100 controlled hours. "Injected scenario" events (delivery failure, stale plan) are identical by '
          'design and show that the comparison is fair.')

code(r'''
gate_cols = [c for c in frame.columns if c.startswith('gate_') and c != 'gate_rejections']
g = pd.concat([compared[compared.study.isin(['main', 'realistic', 'adaptive']) & compared.method.isin(METHOD_ORDER)],
               compared[(compared.study == 'paper_baselines') & (compared.building == REFERENCE)]])
gate_table = g.groupby(['condition', 'method'])[gate_cols].sum()
gate_table = 100 * gate_table.div(g.groupby(['condition', 'method']).size() * 18, axis=0)
gate_table.columns = [c.replace('gate_', '') for c in gate_table.columns]
realistic_gate = gate_table.xs('realistic', level=0)
realistic_gate = realistic_gate.loc[[m for m in METHOD_ORDER + ['el_makroum', 'la_upahem'] if m in realistic_gate.index],
                                    realistic_gate.sum() > 0]
GATE_COLOR = {'flagged_service': '#E69F00', 'planner_infeasible': '#56B4E9', 'blocked_physical': '#A33F00',
              'blocked_service': '#CC79A7', 'rejected_selection': DIAGNOSER, 'model_fallback': '#7F7F7F', 'scenario': '#D0D0D0'}
fig, ax = plt.subplots(figsize=(11.5, 0.36 * len(realistic_gate) + 1.5))
y = np.arange(len(realistic_gate))[::-1]
left = np.zeros(len(realistic_gate))
for column in [c for c in GATE_COLOR if c in realistic_gate.columns]:
    ax.barh(y, realistic_gate[column], left=left, color=GATE_COLOR[column], height=.62, label=column.replace('_', ' '))
    left += realistic_gate[column].to_numpy()
for yi, v in zip(y, left):
    ax.text(v, yi, f' {v:.0f}', va='center', fontsize=7.6)
ax.set_yticks(y, [mlabel(m) for m in realistic_gate.index]); style_method_ticks(ax, list(realistic_gate.index))
for t, m in zip(ax.get_yticklabels(), realistic_gate.index):
    if m != 'full':
        t.set_color(INK)
ax.grid(axis='y', visible=False); ax.set_xlim(0, left.max() * 1.1)
ax.legend(loc='upper left', bbox_to_anchor=(1.01, 1), fontsize=8)
ax.set_xlabel('gate events per 100 controlled hours'); ax.set_title('Safety-gate outcomes, realistic condition (development)')
number = save(fig, 'gate_outcomes'); plt.show()
caption(number, 'Gate events per 100 controlled hours by category and method (development, realistic condition, reference house).')
gate_table.rename(index=mlabel, level=1).round(2)
''')

outcome(key='For the workflow arms the gate only **flags service risk** (9–18 per 100 hours, dispatched unchanged as best effort) '
            'and catches **planner-infeasible** output (3–13 per 100 hours); there are no physical blocks or model fallbacks. The '
            'rule-based HEMS is flagged in 87–88 of every 100 hours, and the adapted literature controllers in 86–97.',
        interpretation='The gate is an independent backstop that our workflow rarely needs and a controller without a fault model '
                       'needs constantly. EECL drives the most planner-infeasible events under noise (12.9 per 100 hours), '
                       'consistent with its false alarms (Chapter 3). Arms that collapse to diagnosis-free behaviour show *fewer* '
                       'events under noise, because they attempt less.',
        caveats='Development data, reference house.')

card('10.3', 'What the comfort gain costs',
     question='Where does each method sit on the comfort–cost plane, and what does our approach pay for its comfort and recovery?',
     why='Every recovery gain in this thesis comes with an energy-cost premium. A reader must be able to judge whether it is worth it.',
     setup='Held-out primary cohort (realistic handover, reference house), mean comfort violation and terminal-adjusted energy cost '
           'per episode over every episode of the cohort; marker size = verified recovery.',
     read='Down = more comfortable, left = cheaper. The lower-left corner is best. Our approach is the large vermillion marker; '
          'the dashed lines through it split the plane into "cheaper but less comfortable" (upper left) and so on.')

code(r'''
order = [m for m in METHOD_ORDER if m in set(held_primary.method)]
pts = held_primary.groupby('method').agg(comfort=('comfort_dh', 'mean'), cost=('cost', 'mean')).reindex(order)
pts['recovery'] = held_primary[held_primary.cohort == 'reactive, recoverable'].groupby('method').verified_recovery.mean()
fig, ax = plt.subplots(figsize=(10.5, 5.6))
for m, r in pts.iterrows():
    edge = INK if m == 'full' else ('#B4561E' if mcolor(m) == VARIANT else 'white')
    ax.scatter(r.cost, r.comfort, s=60 + 340 * r.recovery ** 3, color=mcolor(m), alpha=.95 if m == 'full' else .8,
               edgecolor=edge, linewidth=1.6 if m == 'full' else 1.2, zorder=5 if m == 'full' else 3)
groups = {}
for m, r in pts.iterrows():   # methods that land on (almost) the same point share one label
    key = next((k for k in groups if abs(k[0] - r.cost) < 0.12 and abs(k[1] - r.comfort) < 0.6), (r.cost, r.comfort))
    groups.setdefault(key, []).append(m)
for (cx, cy), members in groups.items():
    members = sorted(members, key=lambda m: m != 'full')
    text = chr(10).join(f"{mlabel(m)} ({pts.loc[m, 'recovery']:.0%})" for m in members)
    ours = 'full' in members
    ax.annotate(text, (np.mean([pts.loc[m, 'cost'] for m in members]), np.mean([pts.loc[m, 'comfort'] for m in members])),
                xytext=(70, 55) if ours else (14, 6), textcoords='offset points', fontsize=7.4, va='bottom',
                color=OURS if ours else INK, fontweight='bold' if ours else 'normal',
                arrowprops=dict(arrowstyle='-', color=OURS, linewidth=.8) if ours else None,
                bbox=dict(facecolor='white', edgecolor='none', alpha=.85, pad=1), zorder=6)
ax.set_ylim(pts.comfort.min() - 1.2, pts.comfort.max() + 1.2)
ax.set_xlim(pts.cost.min() - 0.1, pts.cost.max() + 0.45)
ax.axvline(pts.loc['full', 'cost'], color=OURS, linestyle='--', linewidth=.9, alpha=.6)
ax.axhline(pts.loc['full', 'comfort'], color=OURS, linestyle='--', linewidth=.9, alpha=.6)
ax.set_xlabel('energy cost per episode (terminal-adjusted, lower = cheaper)')
ax.set_ylabel('comfort violation, °C·h per episode (lower = better)')
ax.set_title('Comfort versus energy cost by method (held-out realistic handover cohort); marker size = recovery')
number = save(fig, 'comfort_cost'); plt.show()
se = confirm['secondary_endpoints']
caption(number, 'Each method\'s mean comfort violation against its mean energy cost on the held-out primary cohort; the percentage '
        'is its verified recovery. Confirmatory secondary endpoints (ours − diagnosis-free): '
        + '; '.join(f"{k} {v['estimate']:+.2f} [{v['ci_low']:+.2f}, {v['ci_high']:+.2f}]" for k, v in se.items() if 'estimate' in v) + '.')
pts.rename(index=mlabel).round(3)
''')

outcome(key='Against diagnosis-free replanning, our approach avoids **3.48 °C·h** of comfort violation per episode (CI 2.47 to '
            '4.60) and costs **0.46 more** (CI 0.30 to 0.65), the same trade-off as in development.',
        interpretation='The cheaper methods sit up and to the left: they save energy by not heating or cooling enough when the '
                       'house is faulty, not by being more efficient. No method is both cheaper and more comfortable than our '
                       'approach with comparable recovery; the robust variant buys a little more comfort and recovery for a little '
                       'more cost. Whether the premium is worth it is a user preference that the service contract encodes.',
        caveats='One house and tariff; the cost unit is the terminal-adjusted episode cost of the simulation tariff.')

card('10.4', 'Decision quality: regret and unnecessary interventions',
     question='Of the candidates the planner offered at each hour, did the workflow choose one that was as good as the best in '
              'hindsight? How often did it change the command when keeping the previous one would have been fine?',
     why='Recovery is an episode-level outcome. Regret checks the quality of individual decisions, and the avoidable-change rate '
         'measures needless intervention.',
     setup='Every candidate offered at each post-onset hour is replayed on the plant from the common state over 3 h, with the '
           'method\'s own recorded actions as the frozen continuation; regret is lexicographic (service requirements, then cost). '
           'The omission branch repeats the previous command; a changed command is *avoidable* when the omission still meets every '
           'requirement. Settings frozen as used in development (`replay_freeze_v1.json`) and run once on the 8 test windows.',
     read='(a) Development and held-out headline rates. (b) Zero-regret share per scenario, development (light) vs held-out (dark).')

code(r'''
rd = json.loads((DATA / 'counterfactual_replay.json').read_text())
rt = json.loads((DATA / 'counterfactual_replay_test.json').read_text())


def per_scenario(replay):
    per = pd.DataFrame([dict(scenario=e['scenario'], zero_regret=h.get('regret', 0) <= 1e-9, avoidable=h.get('avoidable'))
                        for e in replay['episodes'] for h in e['hours']])
    return per.groupby('scenario').agg(hours=('zero_regret', 'size'), zero_regret=('zero_regret', 'mean'),
                                       avoidable=('avoidable', lambda s: s.dropna().astype(float).mean()))


sd, st = per_scenario(rd), per_scenario(rt)
scen = sd.join(st, lsuffix='_dev', rsuffix='_held', how='outer').sort_values('zero_regret_dev')
fig = plt.figure(figsize=(14, max(4.2, 0.3 * len(scen) + 1.2)))
gs = fig.add_gridspec(1, 2, width_ratios=[0.8, 1.6], wspace=0.55)
ax = fig.add_subplot(gs[0, 0])
labels = ['zero-regret\ndecisions', 'avoidable\ncommand changes']
dv = [rd['summary']['zero_regret_share'], rd['summary']['avoidable_rate']]
hv = [rt['summary']['zero_regret_share'], rt['summary']['avoidable_rate']]
x = np.arange(2)
ax.bar(x - .2, dv, .38, color=OURS, alpha=.45, label=f"development ({rd['summary']['decision_hours']} hours)")
ax.bar(x + .2, hv, .38, color=OURS, label=f"held-out ({rt['summary']['decision_hours']} hours)")
for xi, a, b in zip(x, dv, hv):
    ax.text(xi - .2, a, f'{a:.1%}', ha='center', va='bottom', fontsize=8); ax.text(xi + .2, b, f'{b:.1%}', ha='center', va='bottom', fontsize=8)
ax.set_xticks(x, labels); ax.set_ylim(0, 1.08); ax.grid(axis='x', visible=False)
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
ax.legend(loc='upper right', fontsize=8); ax.set_title('Headline rates')
ax = fig.add_subplot(gs[0, 1])
y = np.arange(len(scen))
for yi, (s, r) in zip(y, scen.iterrows()):
    if pd.notna(r.zero_regret_dev) and pd.notna(r.zero_regret_held):
        ax.plot([r.zero_regret_dev, r.zero_regret_held], [yi, yi], color='#E0B9A0', linewidth=1.5, zorder=2)
    ax.plot(r.zero_regret_dev, yi, 'o', color=OURS, alpha=.45, markersize=6.5, zorder=3)
    ax.plot(r.zero_regret_held, yi, 'o', color=OURS, markersize=6.5, zorder=4)
ax.set_yticks(y, scen.index, fontsize=7.6); ax.set_xlim(0.4, 1.02); ax.grid(axis='y', visible=False)
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
ax.set_xlabel('share of zero-regret decision hours'); ax.set_title('Zero-regret share by scenario (light: development, dark: held-out)')
panel_labels(fig.axes)
number = save(fig, 'regret_replay'); plt.show()
caption(number, 'Counterfactual replay of the full workflow\'s decisions (3-h horizon, finite candidate set).')
keys = ['episodes', 'decision_hours', 'assessable_fraction', 'zero_regret_share', 'changed_commands', 'avoidable_rate']
display(pd.DataFrame({'development': {k: rd['summary'][k] for k in keys}, 'held-out (frozen replay)': {k: rt['summary'][k] for k in keys}}).round(3))
scen.round(3)
''')

outcome(key='The chosen action had **zero regret in 91.6%** of development and **90.2%** of held-out decision hours; **17.7%** and '
            '**17.5%** of command changes were avoidable. The moderate heating loss (`heating_capacity_065`) is the weakest scenario '
            'in both.',
        interpretation='The decisions are mostly as good as the best offered alternative, and the result replicates on unseen windows '
                       'under frozen settings. The avoidable-change rate is a measurable "unnecessary intervention" rate: in the '
                       'moderate heating loss the planner over-reacts to a fault the house could partly absorb. This is the clearest '
                       'remaining room for improvement in decision quality.',
        caveats='Regret is relative to the finite candidate set, not to a global optimum, over a 3-h horizon.')

card('10.5', 'Computational overhead',
     question='How much computation does each method need per hourly decision?',
     why='A HEMS runs on home hardware with a one-hour control interval; an expensive method must still fit.',
     setup='Mean wall time per controlled hour with the scripted LLM stand-in (14 parallel workers), development campaign.',
     read='Bars coloured by role; our approach highlighted. Live LLM latency (Chapter 11) adds 1–13 s per call on top.')

code(r'''
overhead = compared.groupby('method').agg(decision_ms=('decision_ms', 'mean'), episode_seconds=('wall_seconds', 'mean'))
overhead = overhead.reindex([m for m in METHOD_ORDER + ['full_lookahead', 'full_conditional', 'el_makroum', 'la_upahem']
                             if m in overhead.index]).sort_values('decision_ms')
fig, ax = plt.subplots(figsize=(10, 0.33 * len(overhead) + 1.2))
y = np.arange(len(overhead))
ax.barh(y, overhead.decision_ms, color=[mcolor(m) for m in overhead.index], height=.62)
for yi, v in zip(y, overhead.decision_ms):
    ax.text(v, yi, f' {v:.0f} ms', va='center', fontsize=7.8)
ax.set_yticks(y, [mlabel(m) for m in overhead.index]); style_method_ticks(ax, list(overhead.index))
ax.grid(axis='y', visible=False); ax.set_xlim(0, overhead.decision_ms.max() * 1.15)
ax.set_xlabel('mean wall time per controlled hour, ms (scripted model)')
ax.set_title('Computation per hourly decision')
number = save(fig, 'overhead'); plt.show()
caption(number, 'Mean computation per controlled hour, scripted LLM stand-in.')
overhead.rename(index=mlabel).round(1)
''')

outcome(key='A full-workflow decision takes about **127 ms**; diagnosis and Twin ranking add 40–50 ms over optimizer-only. Only the '
            '3-h look-ahead and conditional plans are expensive (about 0.5 s).',
        interpretation='Computation is far below the one-hour control interval for every method; even a live LLM call (1–13 s median '
                       'latency) fits easily. Only the look-ahead variants would matter on low-power home hardware.',
        caveats='Wall time on the campaign machine with parallel workers; absolute values depend on hardware.')

card('10.6', 'Sensitivity of the episode design: fault timing, tariff planner, season and seed',
     question='Do the main contrasts depend on when the fault starts, on the tariff look-ahead, on the season or on the noise seed?',
     why='Design choices (onset hour, planner horizon, which windows and seeds) could manufacture or hide an effect.',
     setup='Fault timing: catalogue faults starting at 16, 20 or 24 h (seed 2022). Tariff: the same episodes with a one-hour planner '
           'instead of the tariff look-ahead. Season: recoverable clean onset episodes by meteorological season. Seed: the '
           'high-noise comfort contrast per noise seed. All development.',
     read='(a) Comfort advantage of our approach over diagnosis-free replanning by fault onset hour. (b) Effect of the tariff '
          'look-ahead on our approach. (c) Comfort advantage over four comparators by season (°C·h; blue = ours better).')

code(r'''
onset_runs = frame[frame.study.isin(['main', 'onset']) & frame.method.isin(['full', 'diagnosis_free'])
                   & frame.scenario.isin(set(frame[frame.study == 'onset'].scenario)) & (frame.seed == 2022)]
rows = []
for value in sorted(onset_runs.onset_step.unique()):
    r = advantage(onset_runs[onset_runs.onset_step == value], 'diagnosis_free', 'comfort_dh')
    rows.append(dict(label=f'fault onset at hour {int(value)}', **{k: r[k] for k in ('estimate', 'ci_low', 'ci_high', 'pairs')}))
timing = pd.DataFrame(rows)
tariff = frame[frame.study == 'tariff']
ref = frame[(frame.study == 'main') & (frame.seed == 2022) & frame.method.isin(set(tariff.method)) & frame.scenario.isin(set(tariff.scenario))]
t = pd.concat([tariff.assign(planner='one-hour planner'), ref.assign(planner='tariff look-ahead')])
tariff_table = t.groupby(['method', 'planner'])[['cost', 'cost_raw', 'peak_import_kwh', 'comfort_dh', 'ev_deadline_met']].mean()
reactive_main = compared[(compared.study == 'main') & (compared.cohort == 'reactive, recoverable')]
rows = []
for season_name in ('winter', 'spring', 'summer', 'autumn'):
    sub = reactive_main[reactive_main.season == season_name]
    for comparison in ('diagnosis_free', 'adaptive_model', 'bayesian_diagnosis', 'dbn_diagnosis'):
        d = paired(sub, 'full', comparison, 'comfort_dh')
        if len(d):
            rows.append(dict(season=season_name, comparison=comparison, advantage=d['diff'].mean(), pairs=len(d)))
season = pd.DataFrame(rows).pivot_table(index='comparison', columns='season', values='advantage')
season = season[[s for s in ('winter', 'spring', 'summer', 'autumn') if s in season.columns]]

fig = plt.figure(figsize=(16, 3.6))
gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1, 0.95], wspace=0.75)
ax = fig.add_subplot(gs[0, 0])
forest(ax, timing, color=OURS, annotate=False, left_text='diag.-free better', right_text='ours better', xlabel='comfort advantage, °C·h')
ax.set_title('Fault timing')
ax = fig.add_subplot(gs[0, 1])
ft = tariff_table.loc['full'][['cost', 'peak_import_kwh']]
x = np.arange(2)
ax.bar(x - .2, ft.loc['one-hour planner'], .38, color=OURS, alpha=.45, label='one-hour planner')
ax.bar(x + .2, ft.loc['tariff look-ahead'], .38, color=OURS, label='tariff look-ahead')
for xi, (a, b) in enumerate(zip(ft.loc['one-hour planner'], ft.loc['tariff look-ahead'])):
    ax.text(xi - .2, a, f'{a:.1f}', ha='center', va='bottom', fontsize=8); ax.text(xi + .2, b, f'{b:.1f}', ha='center', va='bottom', fontsize=8)
ax.set_xticks(x, ['energy cost\n(terminal-adjusted)', 'peak import,\nkWh']); ax.grid(axis='x', visible=False)
ax.legend(loc='upper left', fontsize=8); ax.set_title('Tariff look-ahead, our approach'); ax.set_ylim(0, ft.to_numpy().max() * 1.25)
ax = fig.add_subplot(gs[0, 2])
heat(ax, season, cmap=DIVERGING.reversed(), norm=TwoSlopeNorm(vcenter=0, vmin=-4.5, vmax=4.5), fmt='{:+.1f}', fontsize=7.8,
     ylabels=[mlabel(m) for m in season.index], rotate=0)
ax.set_title('Comfort advantage by season')
panel_labels(fig.axes)
number = save(fig, 'design_sensitivity'); plt.show()
caption(number, 'Sensitivity checks on development data. (c) Positive (blue) = the comparator has more comfort violation than ours.')
noisy = frame[(frame.study == 'robustness') & (frame.condition == 'noise_high')]
seed_rows = []
for s in (2022, 2023):
    r = advantage(noisy[noisy.seed == s], 'diagnosis_free', 'comfort_dh')
    seed_rows.append(dict(seed=s, contrast='comfort advantage over diagnosis-free, high noise', **{k: r[k] for k in ('pairs', 'estimate', 'ci_low', 'ci_high')}))
display(timing.round(3)); display(tariff_table.rename(index=mlabel, level=0).round(3))
pd.DataFrame(seed_rows).round(3)
''')

outcome(key='The comfort advantage over diagnosis-free replanning **shrinks as the fault starts later** (2.8 → 2.2 → 1.3 °C·h for '
            'onsets at 16, 20 and 24 h) but stays positive; it is positive in **every season** (2.4–3.8 °C·h) and has the same size '
            'for **both noise seeds** (+1.60 and +1.93 °C·h). The tariff look-ahead **halves peak import** (13.7 → 6.8 kWh) and '
            'lowers terminal-adjusted cost (14.43 → 13.43).',
        interpretation='The size of the comfort effect depends on how much of the episode is left after the fault, its direction does '
                       'not. The tariff look-ahead is a validity fix: without it the workflow would look worse on cost and peak than '
                       'it is (it raises raw cost slightly, +0.67, because it pre-charges storage credited at the end). Bayesian and '
                       'DBN diagnosis gain slightly on the SCM in winter and spring.',
        caveats='Development data; the timing study uses catalogue faults and one seed.')
