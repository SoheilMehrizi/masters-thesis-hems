# Chapter 12: synthesis (contribution map, verdicts, findings, limitations). Exec'd by build_v2.py.
md(r'''
---
# Chapter 12: Synthesis

This chapter draws the chapters together: what each element of the approach contributes, the verdict on every hypothesis,
the main findings, and the limits within which they hold.
''')

card('12.1', 'What each element contributes to recovery',
     question='Taken together, which elements of the approach raise verified recovery, which are neutral, and which hurt?',
     why='The individual chapters each answer one contrast. A single view shows the shape of the contribution: what to keep, what '
         'to drop, and what to report as a negative result.',
     setup='One row per element, each the most direct contrast available for it, re-used from the earlier chapters (no new '
           'computation). Colour = strength of evidence: **held-out confirmatory** (pre-registered test), **held-out estimate** '
           '(unseen windows or seeds, frozen rule but not in the confirmatory family) or **development**.',
     read='Change in verified recovery attributable to the element (right = it helps). The chapter where each row is analysed is '
          'given in brackets.')

code(r'''
chapter(12)
EVIDENCE = {'held-out confirmatory': OURS, 'held-out estimate': '#B4561E', 'development': VARIANT}
h = {r['hypothesis']: r for r in confirm['secondary_family']}
rows = [dict(label='Causal diagnosis vs none (H1) [2]', estimate=confirm['H1']['estimate'], ci_low=confirm['H1']['ci_low'],
             ci_high=confirm['H1']['ci_high'], evidence='held-out confirmatory'),
        dict(label='Causal diagnosis vs none, onset cohort (H1 co-primary) [2]', estimate=confirm['H1_onset_co_primary']['estimate'],
             ci_low=confirm['H1_onset_co_primary']['ci_low'], ci_high=confirm['H1_onset_co_primary']['ci_high'],
             evidence='held-out confirmatory'),
        dict(label='SCM vs adaptive-model replanning (H2c) [3]', estimate=h['H2c']['estimate'], ci_low=h['H2c']['ci_low'],
             ci_high=h['H2c']['ci_high'], evidence='held-out confirmatory'),
        dict(label='SCM vs Bayesian diagnoser (H2b) [3]', estimate=h['H2b']['estimate'], ci_low=h['H2b']['ci_low'],
             ci_high=h['H2b']['ci_high'], evidence='held-out confirmatory'),
        dict(label='Twin ranking (H3) [4]', estimate=h['H3']['estimate'], ci_low=h['H3']['ci_low'], ci_high=h['H3']['ci_high'],
             evidence='held-out confirmatory'),
        dict(label='Active probing (H4) [4]', estimate=h['H4']['estimate'], ci_low=h['H4']['ci_low'], ci_high=h['H4']['ci_high'],
             evidence='held-out confirmatory')]
sync = twin_table[twin_table.label == 'Synchronisation removed · dev., handover, realistic'].iloc[0]
rows.append(dict(label='Twin synchronisation [4, 7]', estimate=sync.estimate, ci_low=sync.ci_low, ci_high=sync.ci_high,
                 evidence='development'))
d2r = ablation_table[(ablation_table.arm == 'Ours: + D2 diagnosis check') & (ablation_table.condition == 'realistic')
                     & (ablation_table.metric == 'verified_recovery')].iloc[0]
rows.append(dict(label='D2 diagnosis check, original routing [7]', estimate=d2r.estimate, ci_low=d2r.ci_low, ci_high=d2r.ci_high,
                 evidence='development'))
rows.append(dict(label='Conditional 3-step plans vs single action (H-S1) [6]', estimate=dev_hs1['estimate'],
                 ci_low=dev_hs1['ci_low'], ci_high=dev_hs1['ci_high'], evidence='development'))
rb = robust_table[(robust_table.label == 'held-out: handover, realistic') & (robust_table.metric == 'verified_recovery')].iloc[0]
rows.append(dict(label='Robust ranking while uncertain [8]', estimate=rb.estimate, ci_low=rb.ci_low, ci_high=rb.ci_high,
                 evidence='held-out estimate'))
f2 = json.loads((DATA / 'filter_heldout_v2.json').read_text())['conditions']['noise_high']
rows.append(dict(label='Kalman filter + margin, high noise [9]', estimate=f2['difference'], ci_low=f2['ci95'][0], ci_high=f2['ci95'][1],
                 evidence='held-out estimate'))
dl = p87['full_minus_direct']
rows.append(dict(label='LLM inside the workflow vs scheduling directly [8]', estimate=dl['estimate'], ci_low=dl['ci95'][0],
                 ci_high=dl['ci95'][1], evidence='development'))
rows.append(dict(label='Jev instead of the LLM at D1 (H5) [5]', estimate=jev_held['estimate'], ci_low=jev_held['ci95_window_cluster'][0],
                 ci_high=jev_held['ci95_window_cluster'][1], evidence='held-out estimate'))
contrib = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(12.5, 0.42 * len(contrib) + 1.4))
fig.subplots_adjust(left=0.38, right=0.72)
forest(ax, contrib, colors=[EVIDENCE[e] for e in contrib.evidence], fmt='{:+.2f}', left_text='the element hurts',
       right_text='the element helps', xlabel='change in verified recovery (share of recoverable episodes)')
ax.legend(handles=[Patch(color=c, label=k) for k, c in EVIDENCE.items()], loc='lower right', fontsize=8)
ax.set_title('Contribution map: what each element of the approach adds to verified recovery')
number = save(fig, 'contribution_map'); plt.show()
caption(number, 'Each row repeats the most direct contrast for one element from the chapter in brackets. Filled = 95% interval '
        'excludes zero. H5 (Jev) is a non-inferiority test: its estimate of 0 is the supported result.')
contrib.round(3)
''')

outcome(key='Two elements carry the result: **planning over the causal diagnosis** (+0.24 to +0.30 on held-out data) and **keeping '
            'the Twin synchronised** to the measured state. The robust ranking and the Kalman filter + margin close the remaining '
            'gaps under uncertainty and noise. Twin ranking, probing, conditional plans and the D2 check add nothing or hurt.',
        interpretation='The contribution of the thesis is a **workflow that plans over an uncertain, causally structured belief about '
                       'the fault, on a synchronised Twin, with the LLM choosing among verified options**. It is not diagnostic '
                       'accuracy as such (the SCM does not beat a Bayesian diagnoser, H2b), and not a particular LLM (Chapter 11).',
        caveats='Rows mix confirmatory tests, held-out estimates and development results; only the orange-red rows are confirmatory.')

md(r'''
## 12.2 Hypothesis verdicts

| Hypothesis | Development | **Held-out (confirmatory, frozen rules)** | Chapter |
|---|---|---|---|
| **H1** causal diagnosis vs none (primary) | supported (+0.228) | **supported, +0.255 (CI +0.155 to +0.351), p < 0.0001** | 2 |
| H1 onset cohort (co-primary) | not supported (+0.085) | **supported, +0.236 (CI +0.192 to +0.287)** | 2 |
| H2a vs rule diagnosis | supported | **supported**, p_Holm < 0.0001 | 3 |
| H2b vs Bayesian diagnosis | not supported (−0.011) | **not supported**, +0.035, p_Holm 0.78 | 3 |
| H2c vs adaptive model | not supported after Holm (+0.163) | **supported**, +0.298, p_Holm 0.017 | 3 |
| H3 Twin ranking | not supported (0) | **not supported**, +0.035, p_Holm 0.29 | 4 |
| H4 active probing | not supported (0) | **not supported**, 0, p_Holm 1.00 | 4 |
| H5 Jev at D1 (non-inferiority) | no loss (0, CI 0 to 0) | **supported** under its own frozen rule (fresh seeds; 0, CI 0 to 0) | 5 |
| H-S1 conditional plans | not supported | not part of the confirmatory plan | 6 |

No hypothesis that was supported in development failed on held-out data. Two changed in the other direction: the onset
co-primary and H2c became significant.
''')

md(r'''
## 12.3 Key findings

1. **Causal planning improves recovery after faults; H1 is confirmed on held-out data.** On the pre-registered realistic handover
   cohort (8 unseen windows) our approach verifies recovery in 94.3% of recoverable episodes against 68.8% for diagnosis-free
   replanning (+0.255). The onset co-primary (+0.236), the three unseen test houses (pooled +0.193), ten development houses
   (+0.140) and a live LLM (+0.250) all agree.
2. **The mechanism is uncertainty-aware planning, not named diagnoses.** Under realistic noise the SCM names a cause in only 1–2%
   of hours; the benefit comes from planning over the posterior's plausible causes while it withholds a cause.
3. **The causal workflow beats online parameter adaptation (H2c, +0.298)** but **not a well-specified Bayesian diagnoser (H2b)**,
   the only diagnoser that keeps working under sensor noise. The SCM is the most precise and best-calibrated diagnoser on clean data
   and collapses under noise: the main technical weakness.
4. **Twin synchronisation is essential; Twin ranking (H3), active probing (H4), conditional plans (H-S1), the confounded status and
   the D2 check add nothing or hurt.** These are reported as negative results.
5. **The advantage is largest for cascading and simultaneous faults** (+0.74 for cascades on held-out data), and abstention is the
   right behaviour for faults outside the catalogue.
6. **Recommended configuration: ours + robust when uncertain** (98–100% recovery in every cohort, development and held-out), at
   about +0.2 to +0.7 cost per episode (+0.5 held-out); under high sensor noise, add the Kalman filter + margin (+0.31 on fresh held-out seeds).
7. **The LLM is best used as a chooser among verified options:** scheduling directly, the same model recovers 0.72 instead of 1.00.
   The outcome does not depend on the backbone, the topology, or on delegating routing to a small local model (H5).
8. **Safety holds everywhere** (0 physical and 0 authority violations in 216,144 development and 78,720 held-out runs); the gate
   matters for weak controllers, not for the workflow. **The comfort gain costs energy** (+0.46 per episode against
   diagnosis-free), and 17.5% of command changes were avoidable on held-out windows.
''')

md(r'''
## 12.4 Limitations and threats to validity

* **Development data reused for design.** Chapters 6–11 are mostly development evidence: the development windows were used both to
  design and to read the analysis, so those estimates are optimistic. The held-out test removes this bias for the frozen
  hypotheses (H1–H4, Chapters 2–4) and, under their own frozen rules, for H5, the comfort handler, the Kalman filter, the replay and
  the backbone comparison.
* **Scripted LLM stand-in in both campaigns.** The confirmatory result is for the workflow with the scripted stand-in. Live models
  were used on small samples (2–6 pilot episodes per model; live H1, topologies and direct scheduling on one model, one house, the
  clean condition and development windows; Jev and the backbone comparison on fresh held-out seeds).
* **Small inference units.** The primary test rests on 8 physical windows of one house, a development house whose windows are new.
  H2b, H3 and H4 are underpowered at 8 windows (sample-size decision 2026-12-01), so their nulls are estimates, not evidence of zero
  effect. Test-house estimates rest on 3–8 windows each; the four-house pooled interval resamples only four houses.
* **Ceiling effects.** The Jev (H5) and backbone tests have every arm at or near full recovery: they rule out a loss beyond the
  5-point margin, not every small loss. The backbone subset is 14 of 16 battery faults with 12 recoverable pairs.
* **Strict comfort endpoint.** About half of the development realistic-onset loss of our approach comes from excursions of
  hundredths of a degree (Chapter 9.2). High-noise recovery of our approach varies strongly between held-out seed sets on the
  same windows (0.75, 0.58, 0.47); the filter + margin gain was confirmed on one seed set and the same 8 test windows.
* **Held-out deviation.** The per-house fit of three supplementary diagnosers was missing at the start of the held-out campaign;
  it was fitted by the frozen rules on non-test windows and their runs were rerun under the frozen rerun rule, with a log. Two
  supplementary runs failed on a transient file error, both outside the recovery denominator (Appendix B).
* **Per-house SCM calibration.** The test houses' SCM settings were fitted on clean calibration windows only; under noise they name
  more causes but raise false alarms (Chapter 3).
* **Simulation only.** The plant is CityLearn 3.2.0 with synthetic fault injection; the plant–Twin mismatch is a calibrated thermal
  bias, not field data, and Twin parity is nominal-window parity (Appendix A).
* **Adapted baselines.** El Makroum et al. and LA-UPAHEM are adaptations to this contract and episode length; their numbers are not
  those of the original papers. LA-UPAHEM's runs were re-executed after the audit fix (commit c920cdf). No oracle labels exist for
  the paper baselines on the nine non-reference houses under the realistic condition.
* **Scope.** The end-to-end language interface and prevention before a fault causes a violation are out of scope by researcher
  decision; every cohort (reactive, infeasible, healthy, unknown cause, preference change, delivery failure) is reported separately
  with every assigned failure kept.
* **Live data quality.** 10.4% (DeepSeek) and 3.9% (Claude) of live calls went unanswered and fell back to the safe default.
''')
