# Chapter 9: robustness to sensing and model degradation, and the fixes tested on held-out seeds. Exec'd by build_v2.py.
md(r'''
---
# Chapter 9: Robustness. How do sensor noise and model mismatch change the picture?

The confirmatory *realistic* condition combines three degradations: low sensor noise, a device-level Twin mismatch and a
calibrated plant–Twin thermal bias. This chapter separates them, shows which one breaks which component, explains the one
weakness the development data exposed (recovery of our approach under realistic sensing at onset), and reports the three
fixes that were tried, each frozen and then tested once on fresh held-out seeds.

| Section | Question | Data |
|---|---|---|
| 9.1 | Which degradation hurts which method, and why? | development robustness study |
| 9.2 | How much of the realistic-condition loss is the strict comfort endpoint? | development and held-out, post-hoc re-scoring |
| 9.3 | Fix 1: a noise-aware comfort handler | development sweep, frozen held-out test |
| 9.4 | Fix 2: a Kalman temperature filter with an uncertainty margin | development sweep, two frozen held-out tests |

(The sensor-aware SCM calibration, a third fix aimed at the diagnoser itself, is in Chapter 3, section 3.6.)
''')

card('9.1', 'Degradations one at a time',
     question='Which degradation (sensor noise, device Twin mismatch, plant–Twin thermal mismatch, or their realistic combination) '
              'lowers recovery and comfort, for which method, and through which mechanism?',
     why='"Realistic" is a bundle. Separating it tells the reader whether the method is fragile to noisy sensors, to wrong models, '
         'or to both, and which component to improve.',
     setup='Robustness study: 16 scenarios, 8 development windows × 2 seeds, reference house, onset cohort; clean references from '
           'the main study. Recoverability is re-labelled by the oracle under each condition; scoring always uses the true meters. '
           '(c) is computed from the hour-level diagnosis records of the same runs.',
     read='(a) Verified recovery and (b) comfort violation per method (rows) and condition (columns); our approach is the outlined '
          'top row. (c) The share of representable post-onset hours in which each diagnoser names a cause.')

code(r'''
chapter(9)
CONDITIONS = ['clean', 'noise_low', 'noise_high', 'twin_mismatch', 'thermal_mismatch_plant', 'realistic']
robust = pd.concat([frame[frame.study == 'robustness'],
                    frame[(frame.study == 'main') & frame.scenario.isin(set(frame[frame.study == 'robustness'].scenario))]])
robust = robust[robust.method.isin(set(frame[frame.study == 'robustness'].method)) & (robust.method != 'oracle_witness')]
conds = [c for c in CONDITIONS if c in set(robust.condition)]
order = [m for m in METHOD_ORDER if m in set(robust.method)]
recovery = robust[robust.cohort == 'reactive, recoverable'].pivot_table(index='method', columns='condition',
                                                                        values='verified_recovery', aggfunc='mean').reindex(order)[conds]
comfort = robust.pivot_table(index='method', columns='condition', values='comfort_dh', aggfunc='mean').reindex(order)[conds]
rd = diag[diag.study.isin(['main', 'robustness']) & diag.method.isin(DIAGNOSER_ORDER) & (diag.variant == '')
          & (diag.building == REFERENCE)]
coverage = (rd[rd.representable].groupby(['method', 'condition']).emitted.mean().unstack()
            .reindex([m for m in DIAGNOSER_ORDER if m in set(rd.method)])[[c for c in conds if c in set(rd.condition)]])

fig = plt.figure(figsize=(16, 5.2))
gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.85], wspace=0.08)
SHORT = {'clean': 'clean', 'noise_low': 'low\nnoise', 'noise_high': 'high\nnoise', 'twin_mismatch': 'device\nTwin mism.',
         'thermal_mismatch_plant': 'thermal\nmismatch', 'realistic': 'realistic'}
xl = [SHORT[c] for c in conds]
ax = fig.add_subplot(gs[0, 0])
heat(ax, recovery, cmap=RECOVERY_CMAP, norm=TwoSlopeNorm(vcenter=0.85, vmin=0.4, vmax=1.0), fmt='{:.2f}', fontsize=7.4,
     xlabels=xl, ylabels=[mlabel(m) for m in recovery.index], rotate=0)
style_method_ticks(ax, list(recovery.index))
ax.add_patch(plt.Rectangle((-.5, -.5), len(conds), 1, fill=False, edgecolor=OURS, linewidth=2, zorder=5))
ax.set_title('Verified recovery')
ax = fig.add_subplot(gs[0, 1])
heat(ax, comfort, cmap=SEQUENTIAL, vmin=0, vmax=15, fmt='{:.1f}', fontsize=7.4, xlabels=xl, ylabels=['' for _ in comfort.index], rotate=0)
ax.add_patch(plt.Rectangle((-.5, -.5), len(conds), 1, fill=False, edgecolor=OURS, linewidth=2, zorder=5))
ax.set_title('Comfort violation, °C·h per episode')
ax = fig.add_subplot(gs[0, 2])
heat(ax, coverage, cmap=SEQUENTIAL, vmin=0, vmax=1, fmt='{:.0%}', fontsize=7.4,
     xlabels=[SHORT[c] for c in coverage.columns], ylabels=[DIAGNOSER_LABEL[m] for m in coverage.index], rotate=0)
ax.yaxis.tick_right()
ax.get_yticklabels()[0].set_color(OURS); ax.get_yticklabels()[0].set_fontweight('bold')
ax.set_title('Diagnoser coverage (cause named)')
for a in fig.axes:
    for t in a.get_xticklabels():
        t.set_fontsize(7.4)
panel_labels(fig.axes)
number = save(fig, 'robustness_conditions'); plt.show()
caption(number, 'Development robustness study (onset cohort, reference house, 16 scenarios). (a) Recovery, (b) comfort and '
        '(c) diagnoser coverage under each degradation. Colour in (a) is centred at 0.85.')
display(recovery.rename(index=mlabel).round(3))
comfort.rename(index=mlabel).round(2)
''')

outcome(key='**Sensor noise, not model mismatch, is what breaks the causal diagnoser:** SCM coverage falls from 80% (clean) to '
            '5% (low noise), 0% (high noise) and 2% (realistic), while thermal mismatch alone leaves it working (58%). Recovery of our '
            'approach is 1.00 clean and under either mismatch, 0.91 under either noise level and **0.81 under the realistic '
            'combination**.',
        interpretation='''
* **Most robust:** the robust variant keeps 1.00 under the realistic combination and the Bayesian diagnoser 0.99; the Bayesian
  diagnoser is the only one that keeps naming causes under noise (49–73% coverage), because it models observation noise explicitly.
* **Weakest:** diagnosis-free, rule diagnosis and DBN stay at 0.65–0.79 throughout.
* **The adaptive model** handles device Twin mismatch best on comfort (it is built for parameter drift) but loses 22 points under
  plant thermal mismatch.
* **Why the "realistic" recovery of our approach differs between chapters:** 0.989 is the development handover cohort, 0.831 the
  development onset cohort with all 24 scenarios, 0.811 this onset cohort restricted to the 16 robustness scenarios. Each
  contrast pairs methods on the same episode set, so they are not contradictory.''',
        caveats='Development data; the device Twin mismatch column has 28 recoverable episodes from one window.')

card('9.2', 'How much of the realistic loss is the strict endpoint?',
     question='When our approach "fails" to recover under realistic sensing, how far outside the comfort band is the house?',
     why='The frozen endpoint counts an hour as compliant only if the true temperature never leaves the band (tolerance ε_T = 0). '
         'Excursions of thousandths of a degree count as failures (for example 23.50006 °C against 23.5 °C). Readers need to '
         'know whether the loss is physically meaningful.',
     setup='Post-hoc sensitivity analysis (disclosed): the stored runs are re-scored with a status tolerance ε_T, and recoverability '
           'is re-labelled at the same tolerance (`tolerance_sensitivity.json`). Onset cohort, realistic condition, development and '
           'held-out. The frozen ε_T = 0 result stays the confirmatory one.',
     read='Recovery (y) as the tolerance grows (x, log-like spacing). A curve that jumps between 0 and 0.01 °C means many failures '
          'were tiny excursions.')

code(r'''
tol = pd.read_json(DATA / 'tolerance_sensitivity.json')
fig, axes = plt.subplots(1, 2, figsize=(12.5, 3.6), sharey=True, gridspec_kw=dict(wspace=0.08))
TOL_METHODS = [('full', 'Full workflow (ours)'), ('full_robust', 'Ours + robust when uncertain'), ('diagnosis_free', 'Diagnosis-free')]
eps = sorted(tol.eps_t.unique())
for ax, (source, study) in zip(axes, (('development', 'realistic'), ('held-out', 'realistic'))):
    for method, label in TOL_METHODS:
        r = tol[(tol.source == source) & (tol.study == study) & (tol.condition == 'realistic') & (tol.method == method)].sort_values('eps_t')
        x = [eps.index(e) for e in r.eps_t]
        ax.plot(x, r.recovery, 'o-', color=mcolor(method), linewidth=2.6 if method == 'full' else 1.8,
                markersize=7 if method == 'full' else 5.5, label=label, zorder=4 if method == 'full' else 3)
        last = r.iloc[-1]
        ax.text(x[-1] + .12, last.recovery, f'{last.recovery:.2f}', va='center', fontsize=7.6, color=mcolor(method))
        ax.text(x[0] - .12, r.iloc[0].recovery, f'{r.iloc[0].recovery:.2f}', va='center', ha='right', fontsize=7.6, color=mcolor(method))
    ax.axvspan(-.3, .3, color=SHADE, zorder=0)
    ax.text(0, 0.02, 'frozen\nendpoint', transform=mtransforms.blended_transform_factory(ax.transData, ax.transAxes),
            ha='center', va='bottom', fontsize=7.2, color=MUTED)
    ax.set_xticks(range(len(eps)), [f'{e:g}' for e in eps]); ax.set_xlim(-.7, len(eps) - .3)
    ax.set_xlabel('comfort status tolerance ε_T (°C)'); ax.set_title(f'{source.capitalize()}: onset cohort, realistic')
axes[0].set_ylabel('verified recovery'); axes[1].legend(loc='lower right', fontsize=8)
panel_labels(axes)
number = save(fig, 'tolerance_sensitivity'); plt.show()
caption(number, 'Verified recovery re-scored at increasing comfort tolerances (post-hoc sensitivity). The shaded column is the '
        'frozen endpoint (ε_T = 0).')
keep = tol[tol.method.isin(['full', 'full_robust', 'diagnosis_free']) & (tol.condition.isin(['realistic', 'noise_high']))]
keep.pivot_table(index=['source', 'study', 'condition', 'method'], columns='eps_t', values='recovery').round(3)
''')

outcome(key='A tolerance of **0.01 °C** raises development onset recovery of our approach under realistic sensing from **0.83 to '
            '0.91**: about half of the gap is the strict endpoint.',
        interpretation='The other half is real: under noise and model bias the one-step planner aims at the band edge from a noisy '
                       'temperature, lands just outside, and over-corrects in the next hour. The robust variant reaches 1.00 here, '
                       'but it is worse under pure noise (0.75 vs 0.91), so it is not a general fix. The H1 contrast keeps its sign '
                       'and size at every tolerance. Further analysis found that the whole development gap comes from two '
                       'window-seed pairs (984/2022 and 1776/2022); every other pair recovers 1.00.',
        caveats='Post-hoc and disclosed as such; confirmatory results use ε_T = 0.')

card('9.3', 'Fix 1: a noise-aware comfort handler',
     question='Does planning against a comfort band narrowed by the controller\'s own recent prediction error close the realistic gap '
              'without hurting elsewhere?',
     why='If the gap is the planner aiming at the band edge, a margin should close it. This tests that explanation.',
     setup='The handler narrows the band by k × the spread of recent measured − predicted temperatures (capped), optionally shifted by '
           'their mean (`run_home(comfort_handler=...)`, off by default, not part of any reported method). Development: five '
           'settings on all 1,306 recoverable development episodes. The "margin only, cap 0.2 °C" setting was then frozen with a '
           'decision rule (`handler_freeze_v1.json`) and tested once: 4,608 offline runs, 8 test windows × fresh seeds 2024/2025 × '
           '24 scenarios; primary = realistic, non-inferiority (−5 points, Holm) under clean and both noise levels.',
     read='Change caused by the handler, positive = the handler better. Light rows: development (frozen setting); dark rows: the '
          'held-out test.')

code(r'''
handler = json.loads((DATA / 'comfort_handler_effects.json').read_text())
hh = json.loads((DATA / 'handler_heldout.json').read_text())
CO = {'main/clean': 'onset, clean', 'realistic/realistic': 'onset, realistic', 'robustness/noise_low': 'onset, low noise',
      'robustness/noise_high': 'onset, high noise', 'handover_v3/realistic': 'handover, realistic'}
rows = []
for k, name in CO.items():
    c = handler['k1_nobias_cap02'][k]
    rows.append(dict(source='development', label=f'dev.: {name}', recovery=c['recovery_diff'], rec_lo=c['recovery_ci95'][0],
                     rec_hi=c['recovery_ci95'][1], comfort=-c['comfort_diff_dh'], com_lo=-c['comfort_ci95'][1], com_hi=-c['comfort_ci95'][0]))
for cond, c in hh['conditions'].items():
    rows.append(dict(source='held-out', label=f"held-out: {CONDITION_LABEL[cond].replace(' (confirmatory)', '')}"
                     + (' (primary)' if cond == hh['primary']['condition'] else ''),
                     recovery=c['difference'], rec_lo=c['ci95'][0], rec_hi=c['ci95'][1], comfort=-c['comfort_dh_difference'],
                     com_lo=-c['comfort_ci95'][1], com_hi=-c['comfort_ci95'][0]))
handler_table = pd.DataFrame(rows)
fig, axes = plt.subplots(1, 2, figsize=(13, 3.9), sharey=True, gridspec_kw=dict(wspace=0.1))
colors = [VARIANT if s == 'development' else '#B4561E' for s in handler_table.source]
forest(axes[0], handler_table, est='recovery', lo='rec_lo', hi='rec_hi', colors=colors, annotate=False, margin=-0.05,
       left_text='handler worse', right_text='handler better', xlabel='recovery: handler − full (share)')
forest(axes[1], handler_table, est='comfort', lo='com_lo', hi='com_hi', colors=colors, annotate=False,
       left_text='handler worse', right_text='handler better', xlabel='comfort violation avoided (°C·h)')
axes[0].set_title('Verified recovery'); axes[1].set_title('Comfort')
for ax in axes:
    ax.axhline(len(handler_table) - len(CO) - 0.5, color='#BDBDBD', linewidth=.9, linestyle='--')
panel_labels(axes)
number = save(fig, 'comfort_handler'); plt.show()
caption(number, f"Comfort handler (margin only, cap 0.2 °C) against the full workflow on the same episodes. Dotted line: the "
        f"−5-point non-inferiority margin. Held-out verdict: {hh['verdict']}.")
handler_table.round(3)
''')

outcome(key='**Not adopted.** On held-out seeds the handler does not close the realistic gap (0.896 vs 0.921, −0.025, CI −0.13 to '
            '+0.04), although it is non-inferior elsewhere and gains under low noise (+0.13). It lowers comfort violation in every '
            'condition.',
        interpretation='The recovery effects change sign between development and held-out data, which shows they are driven by a few '
                       'windows rather than by the handler. On fresh seeds the realistic gap of our approach is also smaller (0.921) '
                       'than on the development windows (0.831). The development gap was mostly two difficult window-seed pairs plus '
                       'the strict endpoint; the handler is a **comfort improvement, not a recovery fix**.',
        caveats='The handler setting was chosen on development data after inspecting the gap; held-out seeds are new but the 8 test '
                'windows are the same as in the confirmatory test.')

card('9.4', 'Fix 2: a Kalman temperature filter with an uncertainty margin',
     question='Does filtering the indoor temperature, and keeping a margin proportional to the remaining uncertainty, raise recovery '
              'under high sensor noise without losing elsewhere?',
     why='On held-out seeds our approach recovered only 0.47–0.75 under high noise. Noise is the degradation that breaks the '
         'workflow (9.1), so it is the one worth fixing.',
     setup='Opt-in `run_home(observation_filter=...)`, default off: a Kalman filter on indoor temperature with a slowly drifting '
           'Twin-bias state; the sensor variance is estimated online from the disagreement of the two independent temperature '
           'readings, so exact sensors pass through unchanged; the planner aims inside the band by min(2 × posterior std, 0.3 °C). '
           'Only the planning temperature changes: diagnosis keeps the raw readings and scoring uses the true meters. **Test 1** '
           '(`filter_freeze_v1.json`, 6,144 runs, seeds 2026/2027): filter alone, primary = realistic. **Test 2** '
           '(`filter_freeze_v2.json`, 4,608 runs, seeds 2028/2029): filter + margin, primary = high noise. Both on the 8 test windows.',
     read='Change in recovery (a) and comfort (b) caused by each frozen arm, per condition; positive = the arm better. Dotted line: '
          'the −5-point non-inferiority margin. The primary condition of each test is marked.')

code(r'''
v1 = json.loads((DATA / 'filter_heldout.json').read_text())
v2 = json.loads((DATA / 'filter_heldout_v2.json').read_text())
rows = []
for test, v, part, colour in (('Test 1: filter alone', v1, 'conditions', ABLATED), ('Test 1 (exploratory): filter + margin', v1, 'exploratory', '#9CCBE6'),
                              ('Test 2: filter + margin', v2, 'conditions', OURS)):
    for cond in ('clean', 'noise_low', 'noise_high', 'realistic'):
        c = v[part][cond]
        primary = part == 'conditions' and v['primary']['condition'] == cond
        rows.append(dict(test=test, label=f"{test} · {CONDITION_LABEL[cond].replace(' (confirmatory)', '')}" + (' (primary)' if primary else ''),
                         color=colour, full=c['recovery_full'], arm=c['recovery_arm'], recovery=c['difference'], rec_lo=c['ci95'][0],
                         rec_hi=c['ci95'][1], comfort=-c['comfort_dh_difference'], com_lo=-c['comfort_ci95'][1],
                         com_hi=-c['comfort_ci95'][0], pairs=c['recoverable_pairs']))
filter_table = pd.DataFrame(rows)
fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8), sharey=True, gridspec_kw=dict(wspace=0.1))
forest(axes[0], filter_table, est='recovery', lo='rec_lo', hi='rec_hi', colors=list(filter_table.color), annotate=False, margin=-0.05,
       left_text='filter worse', right_text='filter better', xlabel='recovery: arm − full (share)')
forest(axes[1], filter_table, est='comfort', lo='com_lo', hi='com_hi', colors=list(filter_table.color), annotate=False,
       left_text='filter worse', right_text='filter better', xlabel='comfort violation avoided (°C·h)')
for ax in axes:
    for b in (3.5, 7.5):
        ax.axhline(b, color='#BDBDBD', linewidth=.9, linestyle='--')
axes[0].set_title('Verified recovery'); axes[1].set_title('Comfort')
panel_labels(axes)
number = save(fig, 'kalman_filter'); plt.show()
caption(number, f"Kalman filter arms against the full workflow on fresh held-out seeds. Test 1 verdict: {v1['verdict']}. "
        f"Test 2 verdict: {v2['verdict']}.")
dev = json.loads((DATA / 'observation_filter_dev.json').read_text())
names = {'kf': 'fixed noise', 'kf_nobias': 'fixed, no bias', 'kf_p03': 'fixed, process 0.3', 'kfa_p03': 'adaptive (warm-up bug)',
         'kfa_p03_nogate': 'adaptive, no gate (warm-up bug)', 'kfa2_nogate': 'adaptive (selected for test 1)',
         'kfa2_gate': 'adaptive + gate', 'kfa2_m1': 'adaptive + margin k=1', 'kfa2_m2': 'adaptive + margin k=2 (test 2)'}
dev_rows = {names.get(n, n): {c: v['by_cohort'][c]['recovery_filter'] for c in ('main/clean', 'realistic/realistic',
                                                                               'robustness/noise_low', 'robustness/noise_high')}
            for n, v in dev.items()}
dev_rows['full (no filter)'] = {c: dev['kfa2_m2']['by_cohort'][c]['recovery_full'] for c in ('main/clean', 'realistic/realistic',
                                                                               'robustness/noise_low', 'robustness/noise_high')}
print('Development sweep (onset cohort, verified recovery):')
display(pd.DataFrame(dev_rows).T.round(3))
filter_table.drop(columns='color').round(3)
''')

outcome(key='The filter **alone** does not help (test 1). **Filter + margin raises high-noise recovery from 0.465 to 0.772 (+0.31, '
            'CI +0.06 to +0.61) on fresh held-out seeds — supported**, non-inferior under clean, realistic and low noise, and with '
            'lower comfort violation under every noisy condition.',
        interpretation='Under noise the weakness is not the diagnosis but the **planning temperature**: smoothing it and keeping a '
                       'margin sized to the remaining uncertainty stops the planner from chasing the band edge. Unlike the robust '
                       'variant (which over-reacts to noise) and the comfort handler (window-driven), this fix targets the mechanism '
                       'found in 9.2 and holds on unseen seeds.',
        caveats='Disclosures: the filter + margin arm was chosen for test 2 after test 1; both tests use the same 8 test windows '
                '(new seeds); the gain varies by window (window 4224 with seed 2028 loses); high-noise recovery of our approach varies '
                'strongly between seed sets on the same windows (0.75, 0.58, 0.47). The filter is an opt-in extension, not part of '
                'the confirmatory family.')
