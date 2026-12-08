# Part IX: follow-up studies run after the confirmatory test (development data); exec'd by build_final.py.
md(r'''
---
# Part IX — Follow-up studies after the confirmatory test (development data)

These studies ran after the held-out test (Part VII) and do not change any confirmatory verdict. All of them use
development, fit or calibration windows; none touches a test window or a test house.

| Section | Study | Task |
|---|---|---|
| IX.1 | Completed ablation study: every ablation arm on the handover cohort, the robustness conditions and the nine development houses | P8.8, P8.9 |
| IX.2 | Why `full` loses recovery under the realistic condition (comfort-tolerance sensitivity) | P8.9 |
| IX.3 | Direct LLM scheduling vs the LLM-orchestrated workflow, same live model | P8.7 |
| IX.4 | Live agent topologies: centralised, hierarchical, decentralised | P8.6, P8.11 |
| IX.5 | Jev decision delegation: replay-labelled traces, frozen gates, live development comparison | P7.9, H5 |
| IX.6 | Kalman temperature filter and uncertainty margin: development sweep and two frozen held-out tests | P8.9 |
| IX.7 | Held-out backbone comparison (Claude, Gemini vs gpt-6-luna; amendment 1) | P8.11 |
| IX.8 | Closing P8.2, P8.3, P8.5, P8.14, P8.15: held-out diagnosis and cause-structure tables, frozen replay on held-out windows, scope | P8.2, P8.3, P8.5, P8.14, P8.15 |
''')

# ------------------------------------------------------------------ IX.1 ablations
md(r'''
## IX.1 Completed ablation study

Part III ran the ablation arms on the onset cohort of the reference house only. The completion campaign
(`scripts/simulation/run_ablation_v2.py`, 45,968 runs, 0 failures) adds every arm on the **primary handover cohort**
(clean and realistic), on the five **robustness conditions**, on the **nine development houses** (realistic handover
cohort) and the conditional-plan comparison (H-S1) under the realistic condition. Each arm removes or replaces one
element; the references (`full`, `full_robust`, diagnosis-free, rule-based) come from the same episodes. Verified
recovery is over the oracle-labelled recoverable episodes of each cohort.
''')
code(r'''
camp = pd.read_csv(DATA / 'campaign_v3_runs.csv.gz', low_memory=False)
camp['condition'] = camp['condition'].fillna('clean')
camp['variant'] = camp['variant'].fillna('')
camp['building'] = camp['building'].fillna(REFERENCE)
rec = camp[camp.cohort == 'reactive, recoverable']
ARM = {('full', ''): 'full (reference)', ('full_robust', ''): 'full robust (reference)',
       ('diagnosis_free', ''): 'diagnosis-free (reference)', ('no_twin_ranking', ''): 'no Twin ranking',
       ('full', 'd2'): 'full + D2 routing', ('full', 'd2_no_abstention'): 'full + D2, no abstention',
       ('full', 'd2_no_confounded'): 'full + D2, no confounded status', ('full', 'twin_unsynced'): 'unsynchronised Twin',
       ('full', 'blocking_gate'): 'full, blocking gate', ('full_robust', 'no_abstention'): 'full robust, no abstention',
       ('full_robust', 'no_confounded'): 'full robust, no confounded status',
       ('full_lookahead', ''): 'look-ahead (single action)', ('full_conditional', ''): 'conditional plan',
       ('diagnosis_free', 'blocking_gate'): 'diagnosis-free, blocking gate', ('rule_based', ''): 'rule-based HEMS',
       ('rule_based', 'blocking_gate'): 'rule-based HEMS, blocking gate'}
COLUMNS = {('handover', 'clean'): (('handover_v3', 'ablation_handover'), 'clean', True),
           ('handover', 'realistic'): (('handover_v3', 'ablation_handover'), 'realistic', True),
           ('noise low', ''): (('robustness', 'ablation_robustness'), 'noise_low', True),
           ('noise high', ''): (('robustness', 'ablation_robustness'), 'noise_high', True),
           ('thermal mismatch', ''): (('robustness', 'ablation_robustness'), 'thermal_mismatch_plant', True),
           ('Twin mismatch', ''): (('robustness', 'ablation_robustness'), 'twin_mismatch', True),
           ('9 houses', 'realistic'): (('handover_v3', 'ablation_houses'), 'realistic', False)}
table = {}
for col, (studies, condition, reference_house) in COLUMNS.items():
    sel = rec[rec.study.isin(studies) & (rec.condition == condition)
              & ((rec.building == REFERENCE) if reference_house else (rec.building != REFERENCE))]
    out = sel.groupby(['method', 'variant']).restored.agg(['mean', 'size'])
    table[' / '.join(c for c in col if c)] = {ARM[k]: v['mean'] for k, v in out.iterrows() if k in ARM}
    table[' / '.join(c for c in col if c)]['n (episodes)'] = int(out.loc[('full', ''), 'size']) if ('full', '') in out.index else np.nan
ablation_table = pd.DataFrame(table).reindex([*ARM.values(), 'n (episodes)'])
ablation_table = ablation_table.dropna(how='all')
show = ablation_table.drop('n (episodes)')
fig, ax = plt.subplots(figsize=(11, .42 * len(show) + 1.2))
im = ax.imshow(show.to_numpy(dtype=float), cmap='RdYlGn', vmin=0, vmax=1, aspect='auto')
ax.set_xticks(range(show.shape[1]), show.columns, rotation=25, ha='right')
ax.set_yticks(range(show.shape[0]), show.index)
for i in range(show.shape[0]):
    for j in range(show.shape[1]):
        v = show.iloc[i, j]
        if pd.notna(v):
            ax.text(j, i, f'{v:.2f}', ha='center', va='center', fontsize=8, color='black')
ax.grid(False)
ax.set_title('Verified recovery by ablation arm and cohort (recoverable episodes)', loc='left')
fig.colorbar(im, ax=ax, fraction=.025)
fig.tight_layout(); save(fig, '22_ablation_completion'); plt.show()
ablation_table.round(3)
''')
md(r'''
**Reading.**
* **Twin state synchronisation is the most important component.** Without it (open-loop Twin), recovery drops from
  0.99 to 0.85 (clean handover), 0.73 (realistic handover) and 0.69 on the nine development houses, and comfort
  violations grow several-fold. No other single removal costs as much.
* **D2 routing hurts under noise.** With D2 enabled, a diagnosis that abstains sends the hour to the fallback. That is
  harmless on clean data (0.98) but costly when sensing is poor: 0.54 instead of 0.91 under high noise, and 0.07
  instead of 1.00 under device Twin mismatch, where the diagnosis abstains most. Removing abstention restores most of
  it (0.87, 0.79). **Fix (opt-in `d2_abstention='replan'`):** an unusable diagnosis now replans from candidates
  ranked without it instead of falling back. On the 1,184 recoverable D2 episodes this brings the D2 workflow to the
  level of `full` without D2 in every condition (Twin mismatch 0.07 → 1.00, high noise 0.54 → 0.91, realistic
  0.78 → 0.83; `d2_policy_dev.json`). The default keeps the original routing, which the Jev traces were labelled with.
* **Abstention and the confounded status matter little for `full`**, which ranks by the belief in any case. On
  `full_robust` (which turns uncertainty into worst-case ranking), removing abstention raises high-noise recovery from
  0.75 to 0.91: the robust ranking is what fails under pure noise, not abstention itself.
* **The blocking gate changes nothing for `full` or diagnosis-free** (their proposals already pass the gate), but lifts
  the rule-based HEMS from 0.03 to 0.73 on the clean handover cohort: the gate replaces its failing commands with the
  validated fallback.
* **Look-ahead and conditional plans (H-S1)** match `full` on the handover cohort (1.00 clean; 0.99–1.00 realistic)
  and on the houses (0.98). Under the realistic onset cohort the conditional plan recovers 0.99 vs 0.97 for single-action
  look-ahead (142 episodes): a small difference, development evidence only.
* **No Twin ranking** is within one point of `full` on the reference house and two points lower on the nine houses
  (0.97 vs 0.99), consistent with the held-out H3 null result.
''')

# ------------------------------------------------------------------ IX.2 realistic drop
md(r'''
## IX.2 Why `full` loses recovery under the realistic condition

On the realistic **onset** cohort (development) `full` recovers 0.83 of recoverable episodes, against 1.00 clean.
On the handover cohort, and on held-out data, the drop is small or absent (0.99 and 0.98). Two causes were found:

1. **A strict endpoint.** An hour holds the comfort requirement only if the true temperature never leaves the band
   (ε_T = 0, frozen). Several failures are excursions of thousandths of a degree (for example 23.50006 °C against
   23.5 °C).
2. **A planner that aims at the band edge.** The planner picks the least HVAC effort whose *predicted* temperature
   reaches the band. With sensor noise and model bias the plant lands just outside, and the next hour over-corrects.

The table re-scores the stored runs with a status tolerance ε_T (recoverability re-labelled at the same tolerance).
This is a disclosed post-hoc sensitivity analysis; the frozen ε_T = 0 result stays the confirmatory one.
''')
code(r'''
tol = pd.read_json(DATA / 'tolerance_sensitivity.json')
keep = [('development', 'realistic', 'realistic'), ('development', 'robustness', 'realistic'),
        ('development', 'handover_v3', 'realistic'), ('held-out', 'handover_v3', 'realistic'),
        ('held-out', 'realistic', 'realistic'), ('development', 'robustness', 'noise_high')]
sel = tol[tol.method.isin(['full', 'full_robust', 'diagnosis_free'])]
sel = sel[[k in keep for k in zip(sel.source, sel.study, sel.condition)]]
tolerance_table = sel.pivot_table(index=['source', 'study', 'condition', 'method'], columns='eps_t', values='recovery')
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
for ax, (source, study) in zip(axes, (('development', 'realistic'), ('held-out', 'realistic'))):
    for method, color in (('full', BLUE), ('full_robust', AQUA), ('diagnosis_free', SLATE)):
        r = tol[(tol.source == source) & (tol.study == study) & (tol.condition == 'realistic') & (tol.method == method)]
        ax.plot(r.eps_t, r.recovery, 'o-', color=color, label=method)
    ax.set_title(f'{source}: onset cohort, realistic', loc='left'); ax.set_xlabel('comfort status tolerance ε_T (°C)')
axes[0].set_ylabel('verified recovery'); axes[0].legend(fontsize=8)
fig.tight_layout(); save(fig, '23_tolerance_sensitivity'); plt.show()
tolerance_table.round(3)
''')
md(r'''
**Reading.** A tolerance of 0.01 °C — a hundredth of a degree — raises development onset recovery of `full` under the
realistic condition from 0.83 to 0.91: about half of the gap is the strict endpoint. The rest is real: the temperature
swings around the band edge under noise and model bias. `full_robust` reaches 1.00 there, but it is worse than `full`
under noise alone (0.75 vs 0.91 at high noise), so it is not a general fix. The H1 contrast keeps its sign and size at
every tolerance (Part VII and `tolerance_sensitivity.json`).

**Comfort handler (development; a comfort result, not a recovery fix).** A noise-aware comfort handler plans
against a band narrowed by k times the spread of the controller's own recent measured-minus-predicted temperatures
(capped at 0.3 °C), optionally shifted by their mean (`run_home(comfort_handler=...)`, off by default; not part of
any reported method). It was run on all 1,306 recoverable development episodes of the reference house for three
settings and compared with the stored `full` run of each episode.
'''
)
code(r'''
handler = json.loads((DATA / 'comfort_handler_effects.json').read_text())
names = {'k1_nobias': 'margin only (k = 1)', 'k1': 'margin + shift (k = 1)', 'k05': 'half margin + shift (k = 0.5)',
         'k1_nobias_cap02': 'margin only, cap 0.2', 'k1_nobias_cap015': 'margin only, cap 0.15'}
rows = []
for config, cohorts in handler.items():
    for cohort, c in cohorts.items():
        rows.append(dict(setting=names[config], cohort=cohort,
                         recovery=f"{c['recovery_diff']:+.3f} [{c['recovery_ci95'][0]:+.2f}, {c['recovery_ci95'][1]:+.2f}]",
                         comfort_dh=f"{c['comfort_diff_dh']:+.2f} [{c['comfort_ci95'][0]:+.2f}, {c['comfort_ci95'][1]:+.2f}]"))
handler_table = pd.DataFrame(rows).pivot(index='cohort', columns='setting')
handler_table
''')
md(r'''
**Reading.** Changes against `full` with 95% window-cluster intervals. The handler **lowers comfort violations on
average in every condition for every setting**, clearly so under the realistic condition, low noise and Twin
mismatch (for the margin-only setting −0.89 °C·h under the realistic condition and −1.09 under low noise, both
intervals below zero); on clean episodes the change is negligible. Its effect on **recovery is not established**: margin only lifts
realistic onset recovery from 0.83 to 0.98 but loses 6 points under noise, the shifted settings gain less and are
roughly neutral under noise, and every interval reaches zero. Each change comes from one or two window-seed pairs in
which every scenario flips together (the winter window 984 / 2022 is gained under the realistic condition and lost
under low noise): in windows with large hour-to-hour swings, a 3-hour run with no excursion is close to chance.
The whole development gap of `full` comes from two window-seed pairs (984 / 2022 and 1776 / 2022); every other pair
recovers 1.00. A margin cap of 0.2 °C kept the realistic gain and removed the low-noise loss (the 0.4 °C target band
left by the 0.3 °C cap made the one-step planner oscillate between the band edges), so that setting was frozen with a
decision rule and tested once on fresh held-out seeds (`handler_freeze_v1.json`).
''')
code(r'''
hh = json.loads((DATA / 'handler_heldout.json').read_text())
handler_heldout_table = pd.DataFrame({c: {'full': v['recovery_full'], 'with handler': v['recovery_handler'],
                                          'difference': v['difference'], 'CI low': v['ci95'][0], 'CI high': v['ci95'][1],
                                          'comfort °C·h difference': v['comfort_dh_difference'],
                                          'recoverable pairs': v['recoverable_pairs']}
                                      for c, v in hh['conditions'].items()}).T
print('primary (realistic) closes the gap:', hh['primary']['closes_gap'], '| verdict:', hh['verdict'])
handler_heldout_table.round(3)
''')
md(r'''
**Reading (held-out, 4,608 offline runs, 8 test windows × fresh seeds 2024/2025 × 24 scenarios).** The primary
hypothesis is **not supported**: under the realistic condition the handler recovers 0.896 against 0.921 for `full`
(−0.025, 95% CI −0.13 to +0.04). It is non-inferior under clean data and both noise levels, where it even gains
(+0.13 under low noise, interval above zero), and it lowers comfort violations in all four conditions. The recovery
effects change sign between development and held-out data, which confirms they are window-driven. On fresh data the
realistic gap of `full` is also smaller (0.921; 0.963 on the original held-out seeds) than on the development windows
(0.831). **Conclusion:** the development gap was mostly two difficult window-seed pairs plus the strict endpoint; the
comfort handler is a comfort improvement, not a recovery fix, and is not adopted.
''')

# ------------------------------------------------------------------ IX.3 P8.7
md(r'''
## IX.3 Direct LLM scheduling vs the LLM-orchestrated workflow (P8.7)

The same live model (gpt-6-luna) either **schedules the home directly** — each hour it receives the contract, the
observed state, the published tariff, PV and load forecasts, the diagnosis and the Twin's predicted temperature for
seven HVAC levels, and returns the HVAC, battery and EV commands (`controllers/direct_home.py`, prompt
`direct-home-v1`) — or acts **inside the workflow**, choosing among Twin-ranked, optimiser-generated candidates. Both
pass the same independent gate. The workflow arms are the live H1 runs of the same 40 handover episodes (clean,
reference house, development windows).
''')
code(r'''
p87 = json.loads((DATA / 'live_p87_gpt-6-luna.json').read_text())
p87_table = pd.DataFrame(p87['arms']).T[['episodes', 'verified_recovery', 'comfort_dh', 'cost', 'ev_shortfall_kwh',
                                         'fallback_intervals', 'model_calls', 'tokens', 'provider_seconds', 'invalid']]
p87_table = p87_table.rename(index={'direct_llm': 'LLM schedules directly', 'full': 'LLM inside the workflow',
                                    'diagnosis_free': 'workflow without diagnosis'})
d = p87['full_minus_direct']
print(f"recoverable episodes: {p87['recoverable_episodes']} of {p87['episodes']}; "
      f"workflow − direct verified recovery {d['estimate']:+.3f} (95% CI {d['ci95'][0]:+.3f} to {d['ci95'][1]:+.3f}, "
      f"{d['pairs']} paired episodes)")
fig, axes = plt.subplots(1, 3, figsize=(11, 3))
order = ['LLM schedules directly', 'workflow without diagnosis', 'LLM inside the workflow']
for ax, (col, title) in zip(axes, (('verified_recovery', 'verified recovery'), ('comfort_dh', 'comfort violation (°C·h)'),
                                   ('tokens', 'tokens per episode'))):
    ax.barh(order, p87_table.loc[order, col].astype(float), color=[ORANGE, SLATE, BLUE])
    ax.set_title(title, loc='left'); ax.grid(axis='y', visible=False)
axes[1].set_yticks([]); axes[2].set_yticks([])
fig.tight_layout(); save(fig, '24_direct_vs_orchestrated'); plt.show()
p87_table.astype(float).round(3)
''')
md(r'''
**Reading.** With the same model and the same information, choosing among Twin-ranked, optimiser-generated candidates
recovers every recoverable episode (1.00), while scheduling the devices directly recovers 0.72: a difference of
+0.28 (95% CI +0.13 to +0.44, 32 paired episodes). Direct scheduling also has more comfort violation (3.6 vs 2.0 °C·h)
and needs the fallback more often (2.5 vs 1.0 hours per episode). It uses about half the calls and tokens (13 calls per
episode instead of 24). Its recovery is close to that of the workflow without diagnosis (0.75), which suggests the gain
comes from the diagnosis and the Twin-ranked candidates, not from the language model's own scheduling. One model, one
house, clean condition, development windows.
''')

# ------------------------------------------------------------------ IX.4 topologies
md(r'''
## IX.4 Live agent topologies (P8.6)

The live H1 replication (V.3, hierarchical) was repeated with the **centralised** topology (one coordinator answers
every decision) and the **decentralised** topology (D5 is answered by two agents, who must agree; disagreement falls
back). Same model, same 40 episodes, both arms.
''')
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
topology_table = pd.DataFrame(topo_rows).set_index(['topology', 'method'])
topology_table.round(3)
''')
md(r'''
**Reading.** The topology does not change the H1 effect: `full` recovers 1.00 and diagnosis-free 0.75 under all three
(32 recoverable episodes), with the same comfort and cost. Centralised and hierarchical need about 24 calls per
episode; decentralised needs about 36, because both agents answer D5, and it falls back slightly more often (1.2 vs
1.0 hours) when they disagree. The hierarchical topology stays the default: no outcome gain from either alternative,
and the decentralised one costs 50% more calls.
''')

# ------------------------------------------------------------------ IX.5 Jev
md(r'''
## IX.5 Jev decision delegation (P7.9, H5)

**Design (researcher decisions 2026-12-06, `docs/research/JEV_STUDY_PLAN.md`).** Jev (`typesafe/jev-1.14`) answered
every decision of full-workflow episodes on the **fit and calibration** windows (96 episodes: 16 windows × 6
scenarios; routine, error-recovery and ambiguous cases). Each answer was labelled by **replay**: every outcome the
workflow could dispatch at that hour — the fallback and each offered candidate — was replayed on the plant from the
common state over 3 h with a frozen continuation. A D5 choice is correct if it has zero lexicographic regret against
the best offered candidate; D1 and D2 route choices are labelled through the workflow's routing. A confidence gate
per decision point needs **at most 10% accepted error with at least 30 accepted answers** on fit traces, confirmed on
calibration traces; a point that fails gets no gate and always defers to the LLM.
''')
code(r'''
labels = pd.DataFrame(json.loads((DATA / 'jev_traces_labeled.json').read_text()))
labels['correct'] = [c in a for c, a in zip(labels.choice, labels.accepted_choices)]
labels['top_rank_correct'] = [cs[0] in a for cs, a in zip(labels.candidates, labels.accepted_choices)]
gates = json.loads((ROOT / 'configs/simulation/jev_gates_v1.json').read_text())['gates']
jev_rows = []
for point, g in labels.groupby('point'):
    gate = gates[point]
    jev_rows.append(dict(point=point, decisions=len(g), jev_accuracy=g.correct.mean(),
                         twin_top_rank_accuracy=g.top_rank_correct.mean() if point == 'D5' else np.nan,
                         gate=gate['status'], minimum_confidence=gate.get('minimum_confidence'),
                         fit_accepted_error=(gate.get('fit') or {}).get('accepted_error'),
                         calibration_accepted_error=(gate.get('calibration') or {}).get('accepted_error')))
jev_gate_table = pd.DataFrame(jev_rows).set_index('point')
fig, axes = plt.subplots(1, 3, figsize=(11, 3), sharey=True)
for ax, (point, g) in zip(axes, labels.groupby('point')):
    q = pd.qcut(g.confidence.rank(method='first'), 4, labels=['Q1 (low)', 'Q2', 'Q3', 'Q4 (high)'])
    acc = g.groupby(q, observed=True).correct.mean()
    ax.bar(acc.index.astype(str), acc.values, color=BLUE)
    ax.axhline(.9, color=ORANGE, linestyle='--', linewidth=1)
    ax.set_title(f'{point}: accuracy by Jev confidence quartile', loc='left', fontsize=9)
axes[0].set_ylabel('share of zero-regret choices')
fig.tight_layout(); save(fig, '25_jev_confidence'); plt.show()
jev_gate_table.round(3)
''')
md(r'''
**Reading.** At **D5** Jev picks a zero-regret candidate in 93% of 996 decisions — slightly more often than simply taking
the Twin's top-ranked candidate (91%). Its accepted error is 6.9% on fit and 6.6% on calibration traces, so the frozen
gate accepts every D5 answer (threshold 0; Cascade and Replace coincide). At **D1** Jev always answers "diagnose", the
same as the scripted workflow, and is right in 54% of hours; at **D2** it is right in 59%. Its confidence does not
separate right from wrong answers there (at D1 the lowest-confidence quartile is the most accurate, 74% against 44–49%;
at D2 all quartiles sit at 57–63%), so no threshold reaches 10% error: **D1 and D2 get no gate**. At D5 confidence does
help (82% in the lowest quartile, 96–98% above it), but the error is already under 10% without a threshold. The route labels count a route as wrong when keeping the
current schedule would have been as good over 3 h — often the case in routine hours — which is a strict standard.

**Live development comparison (step 4).** On the 40 live H1 episodes, Jev took over one decision point while
gpt-6-luna kept the other. The LLM-only arm is the live H1 `full` arm.
''')
code(r'''
jd = json.loads((DATA / 'live_jev_dev.json').read_text())
jev_dev_table = pd.DataFrame(jd['arms']).T[['episodes', 'recoverable', 'verified_recovery', 'comfort_dh', 'cost',
                                            'llm_calls', 'llm_tokens', 'jev_calls', 'jev_tokens', 'provider_seconds']]
for name, c in jd['contrasts'].items():
    print(f"{name}: recovery difference {c['estimate']:+.3f} (95% CI {c['ci95'][0]:+.3f} to {c['ci95'][1]:+.3f}); "
          f"non-inferior at −5 points: {c['non_inferior_recovery']}; LLM tokens saved per episode {c['llm_tokens_saved_per_episode']:,.0f}")
jev_dev_table.astype(float).round(2)
''')
md(r'''
**Reading.** Delegating either D5 or D1 to Jev keeps verified recovery at 1.00 (difference 0, 95% CI 0 to 0) and halves
the LLM calls (24 → 12 per episode), saving 15–18 thousand LLM tokens per episode; Jev itself uses 12–13 thousand
tokens, so total tokens fall only modestly (33.5k → 27–31k) and the money saving depends on the two models' prices.
Provider time falls from 97 s to 67–85 s per episode. All three arms reach the ceiling on this clean cohort, so the
comparison shows no loss but cannot show a small one.

**Held-out test (step 5).** The researcher froze **Jev at D1** (Replace; gpt-6-luna keeps D5) in
`configs/simulation/jev_freeze_v1.json` before any run: 64 scenario-stratified handover episodes on the 8 test windows
with fresh seeds 2024 and 2025 (the windows were used once by the confirmatory test; EV contracts and noise draws are
new), clean condition, reference house, against gpt-6-luna at both points. H5 holds if the 2.5% quantile of the paired
recovery difference (window-cluster bootstrap, episodes nested) is above −5 points **and** Jev lowers LLM tokens.
''')
code(r'''
jh = json.loads((DATA / 'jev_heldout.json').read_text())
h5 = jh['h5']
print(f"{h5['pairs']} recoverable pairs over {h5['windows']} windows; Jev at D1 − LLM-only recovery {h5['estimate']:+.3f} "
      f"(window-cluster 95% CI {h5['ci95_window_cluster'][0]:+.3f} to {h5['ci95_window_cluster'][1]:+.3f}); "
      f"LLM tokens saved per episode {h5['llm_tokens_saved_per_episode']:,.0f}; H5 {h5['verdict']}")
jev_heldout_table = pd.DataFrame(jh['arms']).T[['runs', 'failed', 'recoverable', 'verified_recovery', 'comfort_dh', 'cost',
                                                'llm_calls', 'llm_tokens', 'jev_calls', 'jev_tokens', 'provider_seconds']]
jev_heldout_table.astype(float).round(3)
''')
md(r'''
**Reading.** All 128 held-out runs completed. Both arms restore 52 of the 53 recoverable episodes (0.981; the same
episode fails in both), so the paired difference is 0 with a 95% interval of 0 to 0, and Jev at D1 halves the LLM
work (23.9 → 12.2 calls, 32.7k → 15.5k tokens per episode) while adding 11.8k Jev tokens. Comfort is identical and
cost slightly lower. **H5 is supported under the frozen rule.** As in development, both arms sit at the recovery
ceiling: the test rules out a loss larger than the 5-point margin on these episodes, not every small loss. The run
stopped once on an exhausted provider quota; the interrupted episode was discarded and rerun after the recharge.

**What Jev actually decides at D1.** The live D1 offers two routes (replan, keep the schedule) and every model always
replans: gpt-6-luna in 750 of 780 held-out consultations (the other 30 failed and fell back), Jev in 780 of 780 (482
and 487 of 488 in development). Jev at D1 therefore acts as the constant rule "always replan", and the H5 saving is
the saving from not consulting a model at D1. H5 holds as frozen, but it shows that D1 delegation is harmless and
cheap, not that Jev routes well; a fixed rule at D1 would save the same LLM tokens without the Jev tokens.
''')


# ------------------------------------------------------------------ IX.6 Kalman filter
md(r"""
## IX.6 Kalman temperature filter and uncertainty margin (P8.9)

**Why.** Under sensor noise the one-step planner aims at the comfort-band edge from a noisy temperature, so the real
room temperature often leaves the band. On held-out seeds `full` recovered only 0.75 (seeds 2024/2025) under high noise.

**What** (opt-in `run_home(observation_filter=...)`, `src/hems_sim/simulation/observation_filter.py`; default off, so
every earlier result is unchanged):
* a Kalman filter on indoor temperature with a slowly drifting Twin-bias state, predicting with the Twin's change for
  the dispatched action;
* the sensor variance is estimated online from the disagreement of the two independent temperature readings the
  controller receives, so exact sensors pass through and noisy ones are smoothed, without telling the controller the
  condition;
* an uncertainty margin: the planner aims inside the band by min(2 × posterior std, 0.3 °C) on each side;
* only the controller's planning temperature and band change: diagnosis keeps the raw readings (fault evidence is not
  filtered away), scoring uses the true meters. An outlier gate was tried and rejected; learned denoisers
  (autoencoders, forests) were not used because they need clean training pairs and would remove sensor-fault evidence.
""")
code(r"""
dev = json.loads((DATA / 'observation_filter_dev.json').read_text())
names = {'kf': 'fixed noise', 'kf_nobias': 'fixed, no bias', 'kf_p03': 'fixed, process 0.3', 'kfa_p03': 'adaptive (warm-up bug)',
         'kfa_p03_nogate': 'adaptive, no gate (warm-up bug)', 'kfa2_nogate': 'adaptive (selected for test 1)',
         'kfa2_gate': 'adaptive + gate', 'kfa2_m1': 'adaptive + margin k=1', 'kfa2_m2': 'adaptive + margin k=2 (test 2)'}
rows = {}
for name, v in dev.items():
    t = v['by_cohort']
    rows[names.get(name, name)] = {c.split('/')[1] + (' (handover)' if c.startswith('handover') else ''): t[c]['recovery_filter']
                                   for c in ('main/clean', 'realistic/realistic', 'robustness/noise_low', 'robustness/noise_high')}
rows['full (no filter)'] = {c.split('/')[1]: t[c]['recovery_full'] for c in ('main/clean', 'realistic/realistic',
                                                                             'robustness/noise_low', 'robustness/noise_high')}
pd.DataFrame(rows).T.round(3)
""")
md(r"""
**Development reading.** The adaptive filter keeps clean data unchanged and raises realistic recovery, but alone it
loses under pure noise; the margin trades some of that and lowers comfort violations. Effects are driven by a few
winter window-seed pairs, so tuning stopped here and the choice went to held-out tests.
""")
code(r"""
v1 = json.loads((DATA / 'filter_heldout.json').read_text())
v2 = json.loads((DATA / 'filter_heldout_v2.json').read_text())
def table(v, part='conditions'):
    return pd.DataFrame({c: {'full': x['recovery_full'], 'arm': x['recovery_arm'], 'difference': x['difference'],
                             'CI low': x['ci95'][0], 'CI high': x['ci95'][1], 'comfort °C·h diff': x['comfort_dh_difference'],
                             'recoverable': x['recoverable_pairs']} for c, x in v[part].items()}).T.round(3)
print('Test 1 (filter alone, seeds 2026/2027):', v1['verdict'])
display(table(v1))
print('Test 1 exploratory arm (filter + margin):')
display(table(v1, 'exploratory'))
print('Test 2 (filter + margin, seeds 2028/2029):', v2['verdict'])
table(v2)
""")
md(r"""
**Reading.** *Test 1* (`filter_freeze_v1.json`, 6,144 offline runs): the filter alone does **not** raise realistic
recovery on fresh seeds (`full` already recovers 0.934; no change) and non-inferiority under high noise is not shown.
Its exploratory filter + margin arm gained under both noise levels. *Test 2* (`filter_freeze_v2.json`, 4,608 runs,
new seeds 2028/2029) tested that arm, unchanged, as primary under high noise: recovery **0.465 → 0.772 (+0.31,
window-cluster 95% CI +0.06 to +0.61) — supported**, non-inferior under clean, realistic and low noise, and comfort
violations lower under every noisy condition. Disclosures: the arm was chosen for test 2 after test 1, both tests use
the same 8 test windows (new seeds), and the gain varies by window (4224/2028 loses). The filter + margin is an opt-in
extension, not part of the confirmatory family in Part VII.
""")

# ------------------------------------------------------------------ IX.7 backbones
md(r"""
## IX.7 Held-out backbone comparison (P8.11, amendment 1)

The frozen design (`backbone_freeze_v1.json`) compared four backbones with gpt-6-luna on the 64 Jev held-out episodes.
For budget reasons the researcher reduced it to Claude Sonnet 5.5 and Gemini 3.8 Flash on 16 episodes, recorded in
`backbone_amendment1.json` before further runs: the first cohort episode of each window-seed pair (8 test windows ×
seeds 2024/2025). Same workflow, house, condition, estimator and −5-point non-inferiority rule (Holm over 2 contrasts).
""")
code(r"""
bb = json.loads((DATA / 'backbone_subset16.json').read_text())
print('verdict:', bb['verdict'])
display(pd.DataFrame(bb['contrasts']).T[['pairs', 'estimate', 'ci95_window_cluster', 'p_inferior', 'non_inferior_holm']])
pd.DataFrame(bb['arms']).T[['recoverable', 'verified_recovery', 'llm_calls', 'llm_tokens', 'provider_seconds',
                           'invalid_replies_per_episode', 'cost']].astype(float).round(3)
""")
md(r"""
**Reading.** Every backbone restores all 12 recoverable episodes, so both contrasts are 0 (CI 0 to 0) and the workflow
is **robust to the backbone** under the frozen rule. The backbones differ in cost and reliability, not outcome:
Claude used about twice gpt-6-luna's tokens and four times its provider time and gave about four invalid replies per
episode, all absorbed by the safe fallback. Limits: 14 of the 16 episodes are battery faults, every arm is at the
ceiling and 12 pairs give little power. Qwen (33 of 64) and DeepSeek (7 of 64) runs were interrupted by quota and are
descriptive only.
""")


# ------------------------------------------------------------------ IX.8 closing P8.x
md(r"""
## IX.8 Closing P8.2, P8.3, P8.5, P8.14 and P8.15 (researcher decisions 2026-12-08)

The diagnosis and cause-structure tables below are computed from the **existing held-out runs** of the confirmatory test
(Part VII; 8 test windows, seeds 2022/2023, four houses); nothing is rerun and no new hypothesis is tested.
""")
code(r"""
h = json.loads((DATA / 'heldout_p82_p83.json').read_text())
for key in ('reference house / clean', 'reference house / realistic', 'all four houses / realistic'):
    print(key)
    display(pd.DataFrame(h['p82'][key]).T[['coverage', 'accuracy_when_emitted', 'correct_or_withheld',
                                           'false_alarm_rate', 'ece']].astype(float).round(3))
""")
md(r"""
**Reading (P8.2).** The development pattern holds on unseen windows. On clean data the SCM is as accurate as the rule
diagnoser when it names a cause (0.78 vs 0.79) at much higher coverage, with no false alarms and the lowest calibration
error. Under the realistic condition it withholds a cause in almost every hour of the reference house (coverage 0.01),
while the Bayesian diagnoser keeps naming causes (0.62 coverage, 0.54 accuracy). In the three test houses the SCM
names causes in 59–72% of realistic hours because their frozen per-house calibration (zero false alarms on clean
calibration windows) chose a five times wider residual scale than the reference house; calibrated on clean data only,
they also raise false alarms on healthy episodes (7–56%). Recovery stays 0.97–1.00 in every house, so it does not
depend on named causes (H1, Part VII).
""")
code(r"""
rows = []
for key, table in h['p83'].items():
    for family, v in table.items():
        rows.append(dict(cohort=key, family=family, episodes=v['episodes'], full=v['full'], full_robust=v['full_robust'],
                         diagnosis_free=v['diagnosis_free'], bayesian=v['bayesian_diagnosis'],
                         difference=v.get('full_minus_diagnosis_free'), ci_low=(v.get('ci95') or [None])[0],
                         ci_high=(v.get('ci95') or [None, None])[1]))
pd.DataFrame(rows).set_index(['cohort', 'family']).astype(float).round(3)
""")
md(r"""
**Reading (P8.3).** The causal workflow's advantage over diagnosis-free replanning grows with cause complexity on unseen
windows: about +0.3 for single catalogue faults, +0.5 for simultaneous and +1.0 for cascading faults on clean data
(+0.33 and +0.73 under the realistic condition). Intermittent faults and forecast errors are recovered by every method
shown.
""")
code(r"""
rd = json.loads((DATA / 'counterfactual_replay.json').read_text())['summary']
rt = json.loads((DATA / 'counterfactual_replay_test.json').read_text())['summary']
keys = ['episodes', 'decision_hours', 'assessable_fraction', 'zero_regret_share', 'changed_commands', 'avoidable_rate']
pd.DataFrame({'development': {k: rd[k] for k in keys}, 'held-out (frozen replay)': {k: rt[k] for k in keys}}).round(3)
""")
md(r"""
**Reading (P8.14, P8.5).** The replay settings were frozen as used in development (`replay_freeze_v1.json`: horizon
3 h, the method's own continuation, omission = repeat the previous action, lexicographic loss) and run once on the 8 test
windows. The result replicates: zero regret in 90.2% of 855 held-out decision hours (91.6% development) and 17.5% of
command changes avoidable (17.7%), every hour assessable; the 65%-capacity heating fault is again the weakest scenario.

**P8.15 (scope).** Reactive recovery, infeasible, healthy, unknown-cause, preference-change and delivery-failure cohorts
are reported separately throughout with every assigned failure kept. By researcher decision two streams are out of
scope: the end-to-end language interface (experiments start from confirmed structured contracts; the English/Persian
request translation is a platform feature, not evaluated) and prevention before a fault causes a violation.
""")
