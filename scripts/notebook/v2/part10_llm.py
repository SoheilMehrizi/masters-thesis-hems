# Chapter 11: live LLMs, backbones and agent topology. Exec'd by build_v2.py.
md(r'''
---
# Chapter 11: LLM backbones and agent design. Does the choice of model or topology matter?

The campaigns use a **scripted stand-in** for the LLM at the three decision points: D1 (route: replan or keep the
schedule), D2 (optional diagnosis check) and D5 (choose among Twin-ranked candidates). This chapter checks that the
stand-in is faithful, how stable and available real models are, whether the result depends on the backbone, and whether
the agent topology matters. (The live replication of H1 is in Chapter 2, section 2.5; direct LLM scheduling in Chapter 8,
section 8.5; delegation to the small local model Jev in Chapter 5.)

| Section | Question | Data |
|---|---|---|
| 11.1 | Does a live model reproduce the scripted stand-in? | live pilots, development |
| 11.2 | How repeatable are the decisions of six live models? | repeat receipts, development |
| 11.3 | Does the agent topology change the outcome or the cost? | live H1 episodes, three topologies |
| 11.4 | Is the workflow robust to the backbone on unseen data? | held-out backbone comparison (amendment 1) |
''')

card('11.1', 'Live pilots: scripted stand-in versus live models',
     question='When a live model replaces the scripted stand-in on the same episode, do comfort and cost stay the same?',
     why='Every campaign result rests on the scripted stand-in. If live models behave differently, the campaigns would not describe '
         'the real system.',
     setup='Each pilot pairs one episode run with the scripted model and the same episode run with a live model (GapGPT gateway, '
           'development windows). Repeat receipts (`_rep1..3`) run two pilot episodes three times under the current prompt. '
           'Receipts affected by the 2026-12-05 quota exhaustion are quarantined in `reports/setup/live_quota_exhausted_20261205/`.',
     read='Each row is a receipt: live minus scripted comfort and cost on the same episodes (0 = identical), and the fallback hours of '
          'the live run.')

code(r'''
chapter(11)
rows = []
for path in sorted((ROOT / 'reports/setup').glob('live_pilot_*.json')):
    receipt = json.loads(path.read_text(encoding='utf-8'))
    if 'pairs' not in receipt:
        continue
    for pair in receipt['pairs']:
        live, scripted = pair.get('live') or {}, pair.get('scripted') or {}
        lm, sm = live.get('metrics') or {}, scripted.get('metrics') or {}
        rows.append(dict(model=receipt['model'], receipt=path.stem.replace('live_pilot_', ''), scenario=pair['scenario'],
                         live_status=live.get('status'), comfort_live=lm.get('comfort_degree_hours'),
                         comfort_scripted=sm.get('comfort_degree_hours'), cost_live=lm.get('energy_cost_terminal_adjusted'),
                         cost_scripted=sm.get('energy_cost_terminal_adjusted'), fallback_live=live.get('fallback_intervals'),
                         calls=live.get('model_events'), input_tokens=live.get('input_tokens'), output_tokens=live.get('output_tokens')))
live = pd.DataFrame(rows)
pilots = live.groupby('receipt').agg(model=('model', 'first'), pairs=('scenario', 'size'),
                                     completed=('live_status', lambda s: int((s == 'completed').sum())),
                                     comfort_live=('comfort_live', 'mean'), comfort_scripted=('comfort_scripted', 'mean'),
                                     cost_live=('cost_live', 'mean'), cost_scripted=('cost_scripted', 'mean'),
                                     fallback_hours=('fallback_live', 'sum'), calls=('calls', 'sum'))
pilots['comfort_diff'] = pilots.comfort_live - pilots.comfort_scripted
pilots['cost_diff'] = pilots.cost_live - pilots.cost_scripted
fig, axes = plt.subplots(1, 3, figsize=(15, 0.32 * len(pilots) + 1.5), sharey=True, gridspec_kw=dict(wspace=0.1))
y = np.arange(len(pilots))[::-1]
repeat = pilots.index.str.contains('_rep')
for ax, (col, title, unit) in zip(axes, (('comfort_diff', 'Comfort: live − scripted', '°C·h per episode'),
                                         ('cost_diff', 'Cost: live − scripted', 'cost units per episode'),
                                         ('fallback_hours', 'Fallback hours (live run)', 'hours, all pairs'))):
    vals = pilots[col].astype(float)
    ax.barh(y, vals, color=np.where(repeat, DIAGNOSER, '#9CCBE6'), height=.62)
    if col != 'fallback_hours':
        ax.axvline(0, color='#7A7A7A', linewidth=1)
    ax.set_title(title); ax.set_xlabel(unit); ax.grid(axis='y', visible=False)
axes[0].set_yticks(y, list(pilots.index), fontsize=7.6)
axes[2].legend(handles=[Patch(color=DIAGNOSER, label='repeat receipt, current prompt'), Patch(color='#9CCBE6', label='pilot receipt')],
               loc='lower right', fontsize=8)
panel_labels(axes)
number = save(fig, 'live_pilots'); plt.show()
caption(number, 'Live minus scripted outcomes on the same episodes, per receipt (development).')
connectivity = read('reports/setup/model_connectivity.json')
print('Connectivity on', connectivity['recorded_at_utc'], {m['model']: m.get('usable_protocol') or 'NOT USABLE' for m in connectivity['models']})
pilots.round(3)
''')

outcome(key='Every live receipt completed all its paired episodes. **gpt-6-luna reproduces the scripted outcome exactly** on the '
            '6-episode pilot (comfort 1.107 vs 1.107 °C·h, cost 7.257 vs 7.257, 0 fallback hours). Under the current prompt every '
            'model stays within 0.21 °C·h of scripted comfort (Jev is better by 0.14–0.30) and within 0.82 in cost.',
        interpretation='The scripted stand-in is a faithful proxy for a capable live model on these decisions. The large fallback '
                       'counts of Claude Sonnet 5.5 and Gemini come from the **older single-route D1 prompt** (`d1-single-route-v1`): '
                       'unanswered calls for Claude (30% provider-unavailable) and abstentions at D1 for Gemini (29% of calls). Both '
                       'caused safe fallbacks, not bad commands, and motivated the two-route D1 prompt approved on 2026-12-03 that '
                       'every repeat receipt uses.',
        caveats='Small samples: 2–6 pilot episodes per model, development windows.')

card('11.2', 'Repeatability across six live models',
     question='With the same episode, prompt and model, how often do repeated runs make the same decision, and how often does each '
              'model agree with the Twin\'s top-ranked candidate?',
     why='A decision-maker that answers differently each time is hard to certify. Availability (unanswered calls) is a separate, '
         'practical risk.',
     setup='`reports/setup/live_models_summary.json` (written by `scripts/simulation/summarize_live.py`, no API calls): 2 episodes × 3 '
           'repeats per model under the current prompt, about 36 decision hours per model. *Repeat consistency* = share of decision '
           'hours on which the repeats chose the same action; *Twin agreement* = share of choices equal to the Twin\'s top candidate; '
           '*not answered* = calls the provider did not answer (the workflow falls back safely).',
     read='(a) Stability, sorted by repeat consistency. (b) Calls not answered by the provider. (c) Tokens per episode.')

code(r'''
summary = read('reports/setup/live_models_summary.json')
rows = []
for key, v in summary.items():
    if '[' in key or v.get('repeat_consistency') is None:
        continue
    rows.append(dict(model=key, episodes=v['episodes'], calls=v['calls'], repeat_consistency=v['repeat_consistency'],
                     twin_agreement=v['agreement'], provider_unavailable=v['provider_unavailable'], abstained=v['abstained'],
                     invalid=v['invalid'], comfort_diff_vs_scripted=v['mean_comfort_diff'], cost_diff_vs_scripted=v['mean_cost_diff'],
                     violations=v['violations'], tokens_per_episode=v['tokens_per_episode'], latency_median_s=v['latency_median_s']))
repeatability = pd.DataFrame(rows).sort_values('repeat_consistency', ascending=False).set_index('model')
fig, axes = plt.subplots(1, 3, figsize=(15, 0.42 * len(repeatability) + 1.6), sharey=True,
                         gridspec_kw=dict(width_ratios=[1.4, 1, 1], wspace=0.12))
y = np.arange(len(repeatability))[::-1]
ax = axes[0]
for yi, (_, r) in zip(y, repeatability.iterrows()):
    ax.plot([r.repeat_consistency, r.twin_agreement], [yi, yi], color='#C9C9C9', linewidth=2, zorder=2)
    ax.plot(r.repeat_consistency, yi, 'o', color=DIAGNOSER, markersize=8, zorder=3)
    ax.plot(r.twin_agreement, yi, 's', color=ABLATED, markersize=7, zorder=3)
ax.set_xlim(0.5, 1.02); ax.grid(axis='y', visible=False); ax.set_title('Decision stability')
ax.legend(handles=[Line2D([], [], marker='o', color=DIAGNOSER, linestyle='', label='repeat consistency'),
                   Line2D([], [], marker='s', color=ABLATED, linestyle='', label='agreement with Twin top choice')],
          loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=8)
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
ax = axes[1]
ax.barh(y, repeatability.provider_unavailable * 100, color=CONVENTIONAL, height=.6)
for yi, v in zip(y, repeatability.provider_unavailable * 100):
    ax.text(v, yi, f' {v:.1f}%', va='center', fontsize=8)
ax.set_xlim(0, max(1, repeatability.provider_unavailable.max() * 100) * 1.3); ax.grid(axis='y', visible=False)
ax.set_title('Calls not answered by the provider, %')
ax = axes[2]
ax.barh(y, repeatability.tokens_per_episode / 1000, color=VARIANT, height=.6)
for yi, v in zip(y, repeatability.tokens_per_episode / 1000):
    ax.text(v, yi, f' {v:.0f}k', va='center', fontsize=8)
ax.set_xlim(0, repeatability.tokens_per_episode.max() / 1000 * 1.25); ax.grid(axis='y', visible=False)
ax.set_title('Tokens per episode (thousands)')
axes[0].set_yticks(y, repeatability.index)
panel_labels(axes)
number = save(fig, 'live_repeatability'); plt.show()
caption(number, 'Repeatability, availability and token use of six live models under the current prompt (development; about 36 '
        'decision hours per model, so differences of a few points are within sampling noise).')
repeatability.round(3)
''')

outcome(key='Repeat consistency ranges from **0.97 (Gemini 3.8 Flash)** to **0.64 (DeepSeek v4.1 Flash)**; no model caused a '
            'safety violation. The two least consistent models are also the least available (10.4% and 3.9% of calls unanswered).',
        interpretation='Unanswered calls fall back to the safe default and count as disagreements, so part of the lower consistency is '
                       'availability, not reasoning. Jev departs from the Twin\'s top choice often (agreement 0.80) but consistently, '
                       'and its departures lowered comfort violation in the pilot. Inference cost ranges from about 36k (Jev) to 76k '
                       '(Claude) tokens per episode with median latency of 1.3–13 s per call, all well inside the hourly interval. '
                       '**Backbone choice matters more for stability and cost than for outcome.**',
        caveats='About 36 decision hours per model; differences of a few points are noise.')

card('11.3', 'Agent topology: centralised, hierarchical, decentralised',
     question='Does organising the LLM agents differently change recovery, comfort or the number of model calls?',
     why='Multi-agent designs are often proposed for HEMS. If the topology does not matter, the simplest adequate one should be used.',
     setup='The live H1 replication (gpt-6-luna, 40 clean handover episodes, both arms) was run with three topologies. *Hierarchical* '
           '(default): a coordinator routes decisions to specialised agents. *Centralised*: one coordinator answers every decision. '
           '*Decentralised*: D5 is answered by two agents who must agree; disagreement falls back.',
     read='Per topology: our workflow (vermillion) and diagnosis-free (green). (a) Recovery, (b) model calls per episode, (c) fallback '
          'hours per episode.')

code(r'''
topo_rows = []
for topology in ('hierarchical', 'centralized', 'decentralized'):
    t = pd.read_csv(DATA / f'live_h1_gpt-6-luna_{topology}.csv')
    for method, g in t.groupby('method'):
        r = g[g.cohort == 'reactive, recoverable']
        topo_rows.append(dict(topology=topology, method=method, episodes=len(g), recoverable=len(r),
                              verified_recovery=r.restored.mean(), comfort_dh=g.comfort_dh.mean(), cost=g.cost.mean(),
                              fallback_intervals=g.fallback_intervals.mean(), calls=g.calls.mean(),
                              completed=int((g.status == 'completed').sum())))
topology_table = pd.DataFrame(topo_rows)
fig, axes = plt.subplots(1, 3, figsize=(14, 2.9), sharey=True, gridspec_kw=dict(wspace=0.12))
topos = ['hierarchical', 'centralized', 'decentralized']
y = np.arange(len(topos))[::-1]
for ax, (col, title, fmt) in zip(axes, (('verified_recovery', 'Verified recovery', '{:.2f}'), ('calls', 'Model calls per episode', '{:.0f}'),
                                        ('fallback_intervals', 'Fallback hours per episode', '{:.1f}'))):
    for dy, method in ((.18, 'full'), (-.18, 'diagnosis_free')):
        vals = topology_table[topology_table.method == method].set_index('topology').reindex(topos)[col]
        ax.barh(y + dy, vals, height=.34, color=mcolor(method), label=mlabel(method))
        for yi, v in zip(y, vals):
            ax.text(v, yi + dy, ' ' + fmt.format(v), va='center', fontsize=7.6)
    ax.set_xlim(0, topology_table[col].max() * 1.22); ax.set_title(title); ax.grid(axis='y', visible=False)
axes[0].set_yticks(y, [t + (' (default)' if t == 'hierarchical' else '') for t in topos])
axes[0].legend(loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=2, fontsize=8)
panel_labels(axes)
number = save(fig, 'topologies'); plt.show()
caption(number, 'Live H1 episodes (gpt-6-luna, 40 clean handover episodes per arm) under three agent topologies.')
topology_table.set_index(['topology', 'method']).round(3)
''')

outcome(key='The topology **does not change the H1 effect**: our workflow recovers 1.00 and diagnosis-free 0.75 under all three '
            '(32 recoverable episodes), with the same comfort and cost. Decentralised needs about 36 calls per episode instead of 24 '
            'and falls back slightly more often (1.2 vs 1.0 hours).',
        interpretation='The decision quality comes from the workflow (diagnosis, synchronised Twin, verified candidates), not from how '
                       'the agents are arranged. The hierarchical topology stays the default: neither alternative improves an outcome, '
                       'and the decentralised one costs 50% more calls.',
        caveats='One model, one house, clean condition, development windows; every arm is at the recovery ceiling for our workflow.')

card('11.4', 'Held-out backbone comparison',
     question='On unseen windows, does replacing gpt-6-luna with another backbone lose recovery?',
     why='If the result depends on one vendor\'s model, it is a property of that model, not of the method.',
     setup='Frozen design `backbone_freeze_v1.json`, reduced for budget by `backbone_amendment1.json` (recorded before further runs) '
           'to Claude Sonnet 5.5 and Gemini 3.8 Flash against gpt-6-luna on 16 episodes: the first cohort episode of each window-seed '
           'pair (8 test windows × seeds 2024/2025). Same workflow, house and condition; non-inferiority at −5 points, Holm over two '
           'contrasts.',
     read='(a) Recovery (all at the ceiling). (b–d) What each backbone costs to run.')

code(r'''
bb = json.loads((DATA / 'backbone_subset16.json').read_text())
arms = pd.DataFrame(bb['arms']).T.astype(float)
order = ['gpt-6-luna', 'gemini-3.8-flash', 'claude-sonnet-5-5']
arms = arms.reindex([m for m in order if m in arms.index])
fig, axes = plt.subplots(1, 4, figsize=(15.5, 2.5), sharey=True, gridspec_kw=dict(wspace=0.12))
y = np.arange(len(arms))[::-1]
colors = [OURS if m == bb['reference'] else DIAGNOSER for m in arms.index]
for ax, (col, title, scale, fmt) in zip(axes, (('verified_recovery', 'Verified recovery', 1, '{:.2f}'),
                                               ('llm_tokens', 'LLM tokens per episode (k)', 1000, '{:.0f}k'),
                                               ('provider_seconds', 'Provider time per episode (s)', 1, '{:.0f}'),
                                               ('invalid_replies_per_episode', 'Invalid replies per episode', 1, '{:.2f}'))):
    vals = arms[col] / scale
    ax.barh(y, vals, color=colors, height=.6)
    for yi, v in zip(y, vals):
        ax.text(v, yi, ' ' + fmt.format(v), va='center', fontsize=8)
    ax.set_xlim(0, max(vals.max(), 1e-9) * 1.3); ax.set_title(title); ax.grid(axis='y', visible=False)
axes[0].set_yticks(y, [m + (' (reference)' if m == bb['reference'] else '') for m in arms.index])
panel_labels(axes)
number = save(fig, 'backbones_heldout'); plt.show()
caption(number, f"Held-out backbone comparison, 16 episodes, {int(arms.recoverable.iloc[0])} recoverable. Verdict: {bb['verdict']}.")
display(pd.DataFrame(bb['contrasts']).T[['pairs', 'estimate', 'ci95_window_cluster', 'p_inferior', 'non_inferior_holm']])
arms.round(3)
''')

outcome(key='Every backbone restores **all 12 recoverable episodes**; both contrasts are 0 (CI 0 to 0) and the workflow is **robust '
            'to the backbone** under the frozen rule. The backbones differ in cost and reliability: Claude used about twice '
            'gpt-6-luna\'s tokens and four times its provider time, with about four invalid replies per episode, all absorbed by the '
            'safe fallback.',
        interpretation='Combined with 11.1–11.3 and the Jev study (Chapter 5): the outcome is carried by the workflow, and the model '
                       'can be chosen on price, latency and availability.',
        caveats='14 of the 16 episodes are battery faults, every arm is at the ceiling and 12 pairs give little power: the test rules '
                'out a loss beyond 5 points, not every small loss. Qwen (33 of 64) and DeepSeek (7 of 64) runs were interrupted by '
                'quota and are descriptive only.')
