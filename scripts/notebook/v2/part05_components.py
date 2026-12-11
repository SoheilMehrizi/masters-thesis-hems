# Chapters 4-6: H3/H4 (Twin and probing), H5 (Jev delegation), H-S1 (conditional plans). Exec'd by build_v2.py.
md(r'''
---
# Chapter 4 — H3 and H4: Do Twin ranking and active probing help?

**H3.** Ranking the candidate actions on the synchronised Twin, over the diagnostic belief, improves recovery compared
with taking candidates in policy order. **H4.** Actively probing the house (a short, bounded test action chosen by value
of information) improves recovery compared with passive diagnosis, on episodes where passive diagnosis is uncertain.

The Twin has a second role that H3 does not test: it is **re-synchronised from measurements every hour**, so that
candidates are evaluated from the house's actual state. An ablation removes that synchronisation; it is shown next to H3
because the two are easily confused.
''')

code(r'''
def arm_vs_reference(arm, ref, metric, reference_method):
    """Paired advantage of the reference configuration over an ablation arm (positive = the component helps)."""
    data = pd.concat([ref, arm.assign(method='arm')])
    sub = data[data.cohort == 'reactive, recoverable'] if metric in HIGHER_IS_BETTER else data
    return advantage(sub, 'arm', metric, reference=reference_method)
''')

card('4.1', 'Twin ranking (H3) versus Twin synchronisation',
     question='Which of the Twin\'s two roles matters for recovery: ranking the candidates, or tracking the house\'s state?',
     why='The thesis presents the Twin as a core component. Separating its two roles shows what it actually contributes.',
     setup='H3: held-out confirmatory estimate and development contrasts of *no Twin ranking* (handover and onset cohorts, clean and '
           'realistic). Synchronisation: the *open-loop Twin* ablation, never re-synchronised to measurements (development onset '
           'cohort and handover cohort).',
     read='Right = removing the component hurts, i.e. the component helps. Upper block: ranking removed; lower block: '
          'synchronisation removed.')

code(r'''
chapter(4)
rows = []
h3 = {r['hypothesis']: r for r in confirm['secondary_family']}['H3']
rows.append(dict(block='ranking', label='Ranking removed · held-out, handover, realistic (H3 test)', estimate=h3['estimate'],
                 ci_low=h3['ci_low'], ci_high=h3['ci_high'], p=h3['p_holm'], color=INK))
for cohort_name, data in (('handover', handover), ('onset', onset_cohort)):
    for cond in ('clean', 'realistic'):
        part = data[data.condition == cond]
        r = advantage(part[part.cohort == 'reactive, recoverable'], 'no_twin_ranking', 'verified_recovery')
        rows.append(dict(block='ranking', label=f'Ranking removed · dev., {cohort_name}, {cond}', estimate=r['estimate'],
                         ci_low=r['ci_low'], ci_high=r['ci_high'], p=np.nan, color=ABLATED))
for cohort_name, arm_study, ref_studies in (('onset', 'ablation', {'clean': 'main', 'realistic': 'realistic'}),
                                            ('handover', 'ablation_handover', {'clean': 'handover_v3', 'realistic': 'handover_v3'})):
    for cond in ('clean', 'realistic'):
        arm = frame[(frame.study == arm_study) & (frame.condition == cond) & (frame.method == 'full') & (frame.variant == 'twin_unsynced')]
        ref = frame[(frame.study == ref_studies[cond]) & (frame.condition == cond) & (frame.method == 'full') & (frame.variant == '')]
        if cohort_name == 'handover':
            arm, ref = arm[arm.building == REFERENCE], ref[ref.building == REFERENCE]
        r = arm_vs_reference(arm, ref, 'verified_recovery', 'full')
        if r:
            rows.append(dict(block='sync', label=f'Synchronisation removed · dev., {cohort_name}, {cond}', estimate=r['estimate'],
                             ci_low=r['ci_low'], ci_high=r['ci_high'], p=np.nan, color='#7A3A00'))
twin_table = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(12, 4.4))
fig.subplots_adjust(left=0.36, right=0.64)
forest(ax, twin_table, colors=list(twin_table.color), p='p', p_name='p_Holm', left_text='removal helps',
       right_text='the component helps', xlabel='recovery with the component − without it')
ax.axhline(len(twin_table) - 5.5, color='#BDBDBD', linewidth=.9, linestyle='--')
ax.set_title('What the Twin contributes: ranking (H3) versus synchronisation')
number = save(fig, 'twin_roles'); plt.show()
caption(number, 'Upper block: removing Twin ranking (black: the held-out H3 test; green: development). Lower block: running the Twin '
        'open-loop, never re-synchronised to measurements (development ablation).')
twin_table.drop(columns='color').round(3)
''')

outcome(key='**H3 is not supported** (held-out +3.5 points, CI 0 to +9, p_Holm = 0.29), but an **unsynchronised Twin costs 7–26 '
            'points** of recovery.',
        interpretation='The Twin\'s value is in **tracking the house\'s actual state**, which makes the candidate plans feasible; it is '
                       'not in re-ordering a short list of candidates, because the candidate generator already proposes reasonable '
                       'options under the diagnosed causes. The thesis should present the Twin\'s role this way.',
        caveats='Removing ranking still worsens comfort slightly in several development cells; ranking may matter more with a larger '
                'or less curated candidate set.')

card('4.2', 'Active probing versus passive diagnosis (H4)',
     question='Does actively probing the house when the diagnosis is uncertain improve recovery?',
     why='Probing is the classic answer to ambiguous evidence. If it helps, the agent should test the house instead of waiting.',
     setup='Frozen probe policy `probe_policy_v2`. The probe-eligible cohort is defined from the passive run only: episodes with at '
           'least one post-onset hour in which passive diagnosis abstains, is confounded or answers unknown. Held-out test (H4) and '
           'development contrasts (clean and high noise).',
     read='(a) Right = probing helps. (b) How often the active policy actually issued a probe.')

code(r'''
rows = []
h4 = {r['hypothesis']: r for r in confirm['secondary_family']}['H4']
rows.append(dict(label='held-out, realistic, probe-eligible (H4 test)', estimate=h4['estimate'], ci_low=h4['ci_low'],
                 ci_high=h4['ci_high'], p=h4['p_holm'], color=INK))
usage = []
for cond, ref_study in (('clean', 'main'), ('noise_high', 'robustness')):
    passive = frame[(frame.study == ref_study) & (frame.condition == cond) & (frame.method == 'full')]
    active = frame[(frame.study == 'h4') & (frame.condition == cond)]
    passive = passive[passive.scenario.isin(set(active.scenario))]
    eligible = set(passive[passive.passive_gap == 1][['window', 'seed', 'scenario']].itertuples(index=False, name=None))
    for cohort_name, keep in (('all episodes', None), ('probe-eligible', eligible)):
        a = active if keep is None else active[[k in keep for k in zip(active.window, active.seed, active.scenario)]]
        p = passive if keep is None else passive[[k in keep for k in zip(passive.window, passive.seed, passive.scenario)]]
        data = pd.concat([p, a.assign(method='full_active')])
        r = advantage(data[data.cohort == 'reactive, recoverable'], 'full_active', 'verified_recovery')
        if r:   # advantage() is ours − active; H4 asks active − passive
            rows.append(dict(label=f'dev., {CONDITION_LABEL[cond]}, {cohort_name}', estimate=-r['estimate'], ci_low=-r['ci_high'],
                             ci_high=-r['ci_low'], p=np.nan, color=VARIANT))
    usage.append(dict(source=f'development, {CONDITION_LABEL[cond]}', share=float((active.probes_used.fillna(0) > 0).mean()), runs=len(active)))
held_active = held[held.method == 'full_active']
usage.append(dict(source='held-out, all', share=float((held_active.probes_used.fillna(0) > 0).mean()), runs=len(held_active)))
h4_table, usage = pd.DataFrame(rows), pd.DataFrame(usage)
fig, axes = plt.subplots(1, 2, figsize=(14, 3.0), gridspec_kw=dict(width_ratios=[1.3, 1], wspace=1.25))
forest(axes[0], h4_table, colors=list(h4_table.color), p='p', p_name='p_Holm', left_text='passive better', right_text='probing helps',
       xlabel='active − passive, verified recovery', fontsize=7.8)
axes[0].set_title('Effect of active probing on recovery')
axes[1].barh(usage.source, usage.share, color=VARIANT, height=.55)
for yi, (s, n) in enumerate(zip(usage.share, usage.runs)):
    axes[1].text(s, yi, f' {s:.0%} of {n:,} runs', va='center', fontsize=7.8)
axes[1].set_xlim(0, 1); axes[1].invert_yaxis(); axes[1].grid(axis='y', visible=False)
axes[1].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
axes[1].set_title('Runs in which the policy probed at least once')
panel_labels(axes)
number = save(fig, 'h4_probing'); plt.show()
caption(number, '(a) Recovery difference active − passive (black: held-out H4 test). (b) Share of active runs that issued at least one probe.')
display(h4_table.drop(columns='color').round(3)); usage.round(3)
''')

outcome(key='**H4 is not supported**: active probing changes recovery by exactly 0 in every cohort, condition and on held-out data.',
        interpretation='The frozen policy rarely finds a probe worth its cost (most hours: "no valuable probe" or "a single hypothesis '
                       'is already supported"), so active and passive runs are nearly identical. The null result reflects a conservative '
                       'value-of-information threshold more than an uninformative probe. A more aggressive policy would need its own '
                       'pre-registered study.',
        caveats='H4 is underpowered at 8 windows; the estimate is exactly zero because the arms rarely differ.')

md(r'''
---
# Chapter 5 — H5: Can a small local model take over LLM decisions?

**H5.** Delegating one decision point of the workflow to *Jev* (`typesafe/jev-1.14`, a small local model) instead of the
cloud LLM keeps verified recovery within a 5-point non-inferiority margin **and** lowers LLM token use.

**Design (researcher decisions of 2026-12-06).** Jev answered every decision of full-workflow episodes on the FIT and
CALIBRATION windows. Each answer was labelled by **replay**: every option the workflow could dispatch at that hour was
replayed on the plant from the common state over 3 h, and a D5 choice is *correct* if it has zero regret against the best
offered candidate. A confidence gate per decision point needs at most 10% accepted error with at least 30 accepted answers;
a point that fails gets no gate and always defers to the LLM. The selected combination was frozen and tested once on held-out
windows with fresh seeds.
''')

card('5.1', 'How good are Jev\'s decisions, and does its confidence mean anything?',
     question='How often does Jev pick a replay-optimal option at each decision point, and is it more accurate when it is more confident?',
     why='A confidence gate only works if confidence separates right from wrong answers.',
     setup='3,870 replay-labelled Jev decisions on FIT and CALIBRATION windows; D1 = route (diagnose, replan, keep schedule), '
           'D2 = diagnosis check, D5 = candidate choice.',
     read='Bars: share of zero-regret choices by Jev confidence quartile; dashed line: the 90% accuracy required by the gate.')

code(r'''
chapter(5)
labels = pd.DataFrame(json.loads((DATA / 'jev_traces_labeled.json').read_text()))
labels['correct'] = [c in a for c, a in zip(labels.choice, labels.accepted_choices)]
labels['top_rank_correct'] = [cs[0] in a for cs, a in zip(labels.candidates, labels.accepted_choices)]
labels['confidence'] = labels.confidence.astype(float)
gates = json.loads((ROOT / 'configs/simulation/jev_gates_v1.json').read_text())['gates']
fig, axes = plt.subplots(1, 3, figsize=(13.5, 3.2), sharey=True, gridspec_kw=dict(wspace=.12))
jev_rows = []
for ax, (point, g) in zip(axes, labels.groupby('point')):
    q = pd.qcut(g.confidence.rank(method='first'), 4, labels=['Q1\nlow', 'Q2', 'Q3', 'Q4\nhigh'])
    acc = g.groupby(q, observed=True).correct.mean()
    gate = gates[point]
    ax.bar(acc.index.astype(str), acc.values, color=SUPPORTED if gate['status'] == 'gate' else '#B9B9B9', width=.65)
    for i, v in enumerate(acc.values):
        ax.text(i, v + .01, f'{v:.0%}', ha='center', fontsize=8)
    ax.axhline(.9, color=OURS, linestyle='--', linewidth=1.2)
    ax.set_title(f"{point}: overall {g.correct.mean():.0%} correct · gate: {gate['status']}", fontsize=9.5)
    ax.grid(axis='x', visible=False); ax.set_ylim(0, 1.08)
    jev_rows.append(dict(point=point, decisions=len(g), jev_accuracy=g.correct.mean(),
                         twin_top_rank_accuracy=g.top_rank_correct.mean() if point == 'D5' else np.nan, gate=gate['status'],
                         fit_accepted_error=(gate.get('fit') or {}).get('accepted_error'),
                         calibration_accepted_error=(gate.get('calibration') or {}).get('accepted_error')))
axes[0].set_ylabel('share of zero-regret choices')
axes[0].yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
axes[2].text(3.4, .905, 'gate requirement (90%)', ha='right', va='bottom', fontsize=7.5, color=OURS)
panel_labels(axes)
number = save(fig, 'jev_confidence'); plt.show()
caption(number, 'Jev accuracy by confidence quartile at each decision point (replay labels, FIT and CALIBRATION windows). '
        'Green bars: a gate was set; grey: no confidence threshold reached the requirement, so the point defers to the LLM.')
pd.DataFrame(jev_rows).set_index('point').round(3)
''')

outcome(key='At **D5** Jev picks a zero-regret candidate in **93%** of decisions (taking the Twin\'s top candidate would give 91%), '
            'so its gate accepts every answer. At **D1 and D2** its confidence does not separate right from wrong answers and '
            '**no gate** could be set.',
        interpretation='Jev is a good candidate chooser but its routing confidence is uninformative. The D1/D2 labels are strict: a '
                       'route counts as wrong when keeping the schedule would have been as good, which is often the case in routine hours.',
        caveats='Labels use a 3-h replay horizon with a frozen continuation; they measure finite-candidate regret, not global optimality.')

card('5.2', 'Delegation in the closed loop: development and the held-out test (H5)',
     question='If Jev answers one decision point and the LLM the others, is recovery preserved, and how much LLM work is saved?',
     why='Delegating routine decisions to a small local model is the efficiency case for H5.',
     setup='Development: 40 live clean handover episodes, Jev at D5 or at D1 versus LLM-only (gpt-6-luna). Held-out (frozen in '
           '`jev_freeze_v1.json`): Jev at D1, 64 handover episodes on the 8 test windows with fresh seeds 2024/2025, clean condition.',
     read='(a) Verified recovery per arm. (b) Tokens per episode, split into cloud-LLM tokens (dark) and Jev tokens (light).')

code(r'''
jd = json.loads((DATA / 'live_jev_dev.json').read_text())
jh = json.loads((DATA / 'jev_heldout.json').read_text())
arms = [('development', 'llm_only', 'LLM only'), ('development', 'jev_D5', 'Jev at D5'), ('development', 'jev_D1', 'Jev at D1'),
        ('held-out', 'llm_only', 'LLM only'), ('held-out', 'jev_D1', 'Jev at D1')]
rows = [dict(source=s, arm=label, **(jd if s == 'development' else jh)['arms'][k]) for s, k, label in arms]
jev_table = pd.DataFrame(rows)
jev_table['name'] = jev_table.source + ' · ' + jev_table.arm
fig, axes = plt.subplots(1, 2, figsize=(13, 3.2), sharey=True, gridspec_kw=dict(wspace=.1))
y = np.arange(len(jev_table))[::-1]
colors = [OURS if a == 'LLM only' else VARIANT for a in jev_table.arm]
axes[0].barh(y, jev_table.verified_recovery, color=colors, height=.6)
for yi, v, n in zip(y, jev_table.verified_recovery, jev_table.recoverable):
    axes[0].text(v, yi, f' {v:.0%} (n={int(n)})', va='center', fontsize=7.8)
axes[0].set_xlim(0, 1.25); axes[0].set_title('Verified recovery')
axes[0].xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
axes[1].barh(y, jev_table.llm_tokens / 1000, color=OURS, height=.6, label='cloud-LLM tokens')
axes[1].barh(y, jev_table.jev_tokens / 1000, left=jev_table.llm_tokens / 1000, color='#F5D2B8', height=.6, label='Jev tokens (local)')
for yi, a, b in zip(y, jev_table.llm_tokens / 1000, jev_table.jev_tokens / 1000):
    axes[1].text(a + b, yi, f' {a:.1f}k + {b:.1f}k', va='center', fontsize=7.8)
axes[1].set_title('Tokens per episode (thousands)'); axes[1].legend(loc='lower right', fontsize=7.5)
axes[1].set_xlim(0, 48)
axes[0].set_yticks(y, jev_table.name)
for ax in axes:
    ax.grid(axis='y', visible=False)
    ax.axhline(1.5, color='#BDBDBD', linewidth=.8, linestyle='--')
panel_labels(axes)
number = save(fig, 'jev_delegation'); plt.show()
h5 = jh['h5']
caption(number, f"H5 held-out: Jev at D1 − LLM-only recovery {h5['estimate']:+.3f} (95% window-cluster CI "
        f"{h5['ci95_window_cluster'][0]:+.3f} to {h5['ci95_window_cluster'][1]:+.3f}, {h5['pairs']} pairs); LLM tokens saved per "
        f"episode {h5['llm_tokens_saved_per_episode']:,.0f}; verdict: {h5['verdict']}.")
jev_table.drop(columns='name').set_index(['source', 'arm']).round(2)
''')

outcome(key='**H5 is supported.** On held-out windows both arms restore 52 of 53 recoverable episodes (difference 0, CI 0 to 0) '
            'and Jev at D1 halves the cloud-LLM work (32.7k → 15.5k tokens, 23.9 → 12.2 calls per episode), adding 11.8k local Jev tokens.',
        interpretation='Delegation is safe and cheap, but read it carefully: every model, live LLM and Jev, always chooses "replan" at '
                       'D1 in these episodes, so Jev at D1 acts as the constant rule "always replan". H5 shows that D1 delegation '
                       'is harmless and saves cloud calls, not that Jev routes well; a fixed rule at D1 would save the same LLM tokens '
                       'without the Jev tokens.',
        caveats='Both arms sit at the recovery ceiling: the test rules out a loss beyond the 5-point margin, not every small loss. '
                'Clean condition, one house.')

md(r'''
---
# Chapter 6 — H-S1: Do conditional multi-step plans beat single actions?

**H-S1 (supplementary).** Committing to a conditional 3-step plan (each step checked before the next is dispatched)
recovers more often than re-deciding a single action every hour, at the same 3-hour look-ahead.
''')

card('6.1', 'Conditional plans versus single actions',
     question='At equal look-ahead, does committing to a conditional 3-step plan improve recovery, comfort or cost?',
     why='Multi-step plans could act more decisively after a fault; they could also lock the agent into a plan that the next '
         'hour\'s evidence contradicts.',
     setup='Development `hs1` study (16 scenarios, 8 windows × 2 seeds), clean and high noise. Contrasts: 3-h look-ahead vs our '
           'one-hour default; conditional plan vs single-action look-ahead (H-S1). (b) Why committed plans stopped early.',
     read='(a) Right = the first-named configuration is better. (b) Stacked share of plan stops by reason and condition.')

code(r'''
chapter(6)
reference_full = frame[(frame.method == 'full') & frame.study.isin(['main', 'robustness'])]
hs1_all = pd.concat([frame[frame.study == 'hs1'], reference_full]).merge(hs1_scen, on=['scenario', 'condition'])
rows = []
for cond in ('clean', 'noise_high'):
    part = hs1_all[hs1_all.condition == cond]
    for reference, comparison, label in (('full_lookahead', 'full', '3-h look-ahead vs 1-h (single action)'),
                                         ('full_conditional', 'full_lookahead', 'H-S1: conditional plan vs single action')):
        for metric in ('verified_recovery', 'comfort_dh', 'cost'):
            sub = part[part.cohort == 'reactive, recoverable'] if metric in HIGHER_IS_BETTER else part
            r = advantage(sub, comparison, metric, reference=reference)
            if r:
                rows.append(dict(condition=CONDITION_LABEL[cond], contrast=label, **{k: v for k, v in r.items() if k != 'label'}))
hs1_table = pd.DataFrame(rows)
hs1_table['label'] = hs1_table.contrast + ' · ' + hs1_table.condition
stops = pd.DataFrame(extras['plan_stops']).fillna(0)
stops = stops[[c for c in ('clean', 'noise_low', 'noise_high', 'thermal_mismatch_plant', 'realistic') if c in stops.columns]]
share = stops / stops.sum()
fig = plt.figure(figsize=(14, 7.6))
gs = fig.add_gridspec(2, 3, height_ratios=[1, 0.85], wspace=0.22, hspace=0.5)
for k, (metric, title) in enumerate((('verified_recovery', 'Recovery'), ('comfort_dh', 'Comfort avoided (°C·h)'), ('cost', 'Cost saved'))):
    ax = fig.add_subplot(gs[0, k])
    sub = hs1_table[hs1_table.metric == metric]
    forest(ax, sub.assign(label=[l.replace(' vs ', '\nvs ') for l in sub.label]), colors=[VARIANT if 'H-S1' in c else '#C9C9C9' for c in sub.contrast],
           fmt='{:+.2f}', annotate=False, left_text='worse', right_text='better', fontsize=7)
    if k:
        ax.set_yticklabels([])
    ax.set_title(title)
ax = fig.add_subplot(gs[1, :])
left = np.zeros(share.shape[1])
REASON_COLOR = {'completed': SUPPORTED, 'previous_step_not_verified': OURS, 'diagnosis_changed': DIAGNOSER,
                'step_not_admitted': '#E69F00', 'precondition_failed': '#CC79A7', 'contract_changed': '#56B4E9', 'fallback': '#7F7F7F'}
for reason in [r for r in REASON_COLOR if r in share.index]:
    ax.barh([CONDITION_LABEL[c] for c in share.columns], share.loc[reason], left=left, color=REASON_COLOR[reason],
            label=reason.replace('_', ' '), height=.6)
    left += share.loc[reason].to_numpy()
ax.invert_yaxis(); ax.set_xlim(0, 1); ax.grid(axis='y', visible=False)
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:.0%}'))
ax.set_title('Why committed plans stopped (share of plan stops, every study with conditional plans)'); ax.legend(fontsize=8, loc='center left', bbox_to_anchor=(1.01, 0.5), ncol=1)
panel_labels(fig.axes)
number = save(fig, 'hs1_plans'); plt.show()
caption(number, '(a–c) Paired contrasts on the hs1 episodes (H-S1 rows coloured). (d) Reasons committed plans ended, across every '
        'study that used conditional plans; "completed" = the plan ran all its steps.')
hs1_table[['condition', 'contrast', 'metric', 'pairs', 'estimate', 'ci_low', 'ci_high']].round(3)
''')

outcome(key='**H-S1 is not supported**: conditional plans give no recovery gain (+0.008, CI 0 to +0.024 clean; 0 under high noise) '
            'and no comfort gain, and they **cost more** on clean data.',
        interpretation='Committed plans rarely survive contact with a changing belief: most stop early because the previous step could '
                       'not be verified or the diagnosis changed, and only a small share run to completion. Re-deciding every hour is as '
                       'good and cheaper. The 3-h look-ahead itself is useful for cost and peak import (Chapter 10).',
        caveats='Development data only; supplementary hypothesis, never tested on held-out data.')
