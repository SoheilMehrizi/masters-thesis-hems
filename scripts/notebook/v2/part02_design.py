# Chapter 1: experimental design. Exec'd by build_v2.py.
md(r'''
---
# Chapter 1 — Experimental design

This chapter explains how the evidence was produced: the hypotheses, the system and the compared methods, the
data split and held-out lock, the episode and cohort definitions, the statistics, and what was run. Checks that
the experiments rest on (contract tests, Twin parity, calibrated components) are in Appendix A.

## 1.1 Research questions and hypotheses

| ID | Plain-language question | Contrast on verified recovery | Role in the protocol | Chapter |
|---|---|---|---|---|
| **H1** | Does causal diagnosis help the agent recover from faults? | ours − diagnosis-free | **confirmatory (primary)** | 2 |
| H1 onset | Same question when the agent controls from the moment of the fault | ours − diagnosis-free, onset cohort | co-primary | 2 |
| H2a | Is the SCM better than a rule-based diagnoser? | ours − rule diagnosis | secondary (Holm family) | 3 |
| H2b | Is the SCM better than a Bayesian diagnoser? | ours − Bayesian diagnosis | secondary (Holm family) | 3 |
| H2c | Is a causal model better than online re-estimation of device parameters? | ours − adaptive model | secondary (Holm family) | 3 |
| H3 | Does ranking candidate actions on the Twin help? | ours − no Twin ranking | secondary (Holm family) | 4 |
| H4 | Does active probing help diagnosis? | active − passive (probe-eligible episodes) | secondary (Holm family) | 4 |
| H5 | Can a small local model (Jev) take over a decision without loss? | Jev − LLM-only, margin −5 points | separate frozen test | 5 |
| H-S1 | Do conditional multi-step plans beat single actions? | conditional − single action | supplementary | 6 |

**Primary endpoint: verified recovery.** An episode counts as recovered when the comfort, EV-deadline and device
contract is met again, and stays met for 3 consecutive hours, by a cutoff that the evaluator-only oracle witness has
shown to be reachable. Episodes the witness cannot recover are *infeasible*: they leave the recovery denominator but stay
in the comfort and cost analyses. **Secondary endpoints:** comfort violation (°C·h), EV shortfall (kWh), terminal-adjusted
energy cost, peak import, diagnostic accuracy, coverage and calibration, safety-gate events and decision regret.
''')

card('1.2', 'The system and the compared methods',
     question='What exactly is "our approach", and what does each comparator change?',
     why='Every comparison in this notebook changes one link of the same closed loop and keeps the rest fixed. That is '
         'what allows a difference between two arms to be attributed to the changed component.',
     setup='One house simulated in CityLearn 3.2.0 (ResStock 2018 homes) with HVAC, EV charging, PV, a stationary battery '
           'and fixed loads. A fault is injected into the plant; every hour the agent observes noisy measurements and decides.',
     read='Boxes are the stages of the hourly loop; our contribution is outlined in vermillion. The tags under each stage '
          'name the comparators and ablations that replace that stage, and the hypothesis they test.')

code(r'''
chapter(1)
fig, ax = plt.subplots(figsize=(14, 6.0))
ax.set_xlim(0, 100); ax.set_ylim(-2, 47); ax.axis('off')
stages = [  # (x, title, body, ours?)
    (1.0, 'Sensing', 'noisy temperature,\nenergy, EV, battery\nmeasurements', False),
    (15.5, 'Causal diagnosis', 'dynamic SCM over\n10 cause hypotheses;\ncan abstain', True),
    (30.0, 'Candidate actions', 'optimizer proposes\nschedules under the\nlikely causes', False),
    (44.5, 'Twin evaluation', 'synchronised Twin\nranks candidates\nover the belief', True),
    (59.0, 'LLM decisions', 'D1 route · D2 check\nD5 choose candidate', False),
    (73.5, 'Safety gate', 'independent physical,\nauthority and service\nchecks', True),
    (88.0, 'Plant', 'CityLearn house\nwith injected fault', False)]
W, H, Y = 11.5, 13, 21
for x, title, body, ours in stages:
    face = '#FDEFE6' if ours else ('#FFF4EB' if title == 'Plant' else '#F4F6F8')
    edge = OURS if ours else ('#C98A5A' if title == 'Plant' else '#9AA5B1')
    ax.add_patch(FancyBboxPatch((x, Y), W, H, boxstyle='round,pad=0.35,rounding_size=1.2', facecolor=face,
                                edgecolor=edge, linewidth=2.2 if ours else 1.2))
    ax.text(x + W / 2, Y + H - 2.2, title, ha='center', va='center', fontsize=9.5, fontweight='bold',
            color=OURS if ours else INK)
    ax.text(x + W / 2, Y + 5.2, body, ha='center', va='center', fontsize=7.8, color=INK, linespacing=1.25)
for (x0, *_), (x1, *_) in zip(stages, stages[1:]):
    ax.annotate('', xy=(x1 - 0.5, Y + H / 2), xytext=(x0 + W + 0.5, Y + H / 2),
                arrowprops=dict(arrowstyle='-|>', color='#6B6B6B', lw=1.3))
# hourly feedback loop and Twin synchronisation
ax.annotate('', xy=(1 + W / 2, Y + H + 0.6), xytext=(88 + W / 2, Y + H + 0.6),
            arrowprops=dict(arrowstyle='-|>', color='#6B6B6B', lw=1.2, connectionstyle='arc3,rad=0.18'))
ax.text(50, 45.6, 'the loop closes every hour: the plant produces new measurements', ha='center', fontsize=8, color=MUTED)
ax.annotate('', xy=(44.5 + W / 2, Y + H + 0.6), xytext=(7, Y + H + 0.6),
            arrowprops=dict(arrowstyle='-|>', color=OURS, lw=1.2, linestyle='--', connectionstyle='arc3,rad=-0.25'))
ax.text(27, 38.6, 'Twin re-synchronised from measurements', ha='center', fontsize=7.6, color=OURS)
# what each comparator changes: one tag box under each stage
import textwrap
tags = [(15.5, [('H1', 'removed: Diagnosis-free, Optimizer only'), ('H2a/b', 'Rule / Bayesian diagnosis'),
                ('H2c', 'Adaptive model (no SCM)'), ('ref.', 'DBN, EECL, Agentic FDD')]),
        (30.0, [('var.', 'causal candidates'), ('var.', 'robust when uncertain'), ('H-S1', 'conditional 3-step plans')]),
        (44.5, [('H3', 'no Twin ranking'), ('abl.', 'open-loop (unsynced) Twin'), ('H4', 'active probing')]),
        (59.0, [('abl.', 'D2 check on/off'), ('H5', 'Jev replaces the LLM at D1'), ('Ch. 8', 'LLM schedules directly')]),
        (73.5, [('abl.', 'blocking gate'), ('Ch. 8', 'Rule-based HEMS, El Makroum, LA-UPAHEM replace stages 2–5')])]
for x, items in tags:
    yy = Y - 2.6
    for badge, text in items:
        color = ABLATED if badge in ('abl.', 'var.') else DIAGNOSER
        ax.text(x + 0.1, yy, badge, fontsize=6.8, fontweight='bold', color=color, va='top')
        wrapped = textwrap.fill(text, 24)
        ax.text(x + 3.4, yy, wrapped, fontsize=6.9, va='top', color=INK, linespacing=1.15)
        yy -= 1.95 * (wrapped.count(chr(10)) + 1) + 0.5
ax.text(1, -1.0, 'Blue labels: hypotheses or comparisons that replace this stage. Green labels: variants and ablations. '
        'Vermillion outline: the components contributed by this thesis.', fontsize=7.8, color=MUTED)
ax.set_title('The closed-loop workflow and where each compared method differs')
number = save(fig, 'workflow'); plt.show()
caption(number, 'The hourly control loop of our approach. A comparator changes one stage and keeps the others, so a paired '
        'difference between our approach and that comparator isolates the changed stage. The safety gate sits after every '
        'decision maker, including live LLMs, so no method can dispatch an unchecked command.')
''')

md(r'''
**Compared methods, grouped by role.**

| Role | Method | What it is | Tests |
|---|---|---|---|
| **Our approach** | **Full workflow** | SCM diagnosis → candidates under the most likely cause → Twin ranking over the belief → LLM choice → gate; tariff look-ahead | reference |
| Variants of ours | + robust when uncertain | worst-case ranking while the diagnosis abstains | uncertainty handling |
| | + causal candidates | candidates under every supported cause | uncertainty handling |
| | + active probing | one bounded diagnostic probe chosen by value of information (`probe_policy_v2`) | H4 |
| | + 3-h look-ahead / + conditional plans | single action vs committed 3-step conditional plan, same look-ahead | H-S1 |
| Component removed | Diagnosis-free | plans as if the house were healthy (agent step kept) | **H1** |
| | Optimizer only | as diagnosis-free, without the agent step | H1 |
| | No Twin ranking | candidates in policy order | H3 |
| Alternative diagnosers | Rule / Bayesian diagnosis | diagnostic engine substituted | H2a / H2b |
| | DBN / EECL / Agentic FDD | reference-paper diagnosers, fitted on FIT, selected on CALIBRATION windows | H2 (supplementary) |
| | Adaptive model | online re-estimation of five device parameters, no causal model, no abstention | H2c |
| Conventional / literature | Rule-based HEMS | thermostat and EV rules | conventional reference |
| | El Makroum et al. / LA-UPAHEM (adapted) | published controllers, run on the scenarios their papers cover | literature baselines |
| *Evaluator only* | *Oracle witness* | *knows the true fault and severity; labels recoverability; never compared* | cohorts |

The campaign uses a **scripted stand-in** for the LLM at the decision points D1, D2 and D5; live models replace it in
Chapters 2.6, 5 and 11.
''')

card('1.3', 'Data split and the held-out lock',
     question='Which data were used to build the method, and which were kept for the final test?',
     why='Results read on the same data that were used to design and tune a method are optimistic. A locked test set '
         'removes that bias for the hypotheses tested on it.',
     setup='The 2018 weather year is cut into physical windows. `stratified_split_v2` gives each of four roles two '
           'windows per season: FIT (parameter fitting), CALIBRATION (threshold and model selection), DEVELOPMENT '
           '(all development results) and TEST (locked; run once after the protocol freeze). Three test houses, one per '
           'climate, were also locked.',
     read='Each bar is one physical window, placed at its start hour; colour gives its role. Season bands are shaded.')

code(r'''
split = read('configs/simulation/stratified_split_v2.json')
assert split['test_access_enabled'] is False, 'held-out access must stay disabled in the development configuration'
used = sorted({int(str(w).split(':')[-1]) for w in frame['window'].dropna().unique()})
assert not set(used) & set(split['physical_group_starts']['test']), 'a test window appears in the development results'
ROLE_BAR = {'fit': '#9AA5B1', 'calibration': '#56B4E9', 'development': DIAGNOSER, 'test': OURS}
fig, ax = plt.subplots(figsize=(13, 3.0))
seasons = [(0, 1416, 'winter'), (1416, 3624, 'spring'), (3624, 5832, 'summer'), (5832, 8016, 'autumn'), (8016, 8760, 'winter')]
for i, (a, b, name) in enumerate(seasons):
    ax.axvspan(a, b, color='#F6F6F6' if i % 2 == 0 else 'white', zorder=0)
    ax.text((a + b) / 2, 4.15, name, ha='center', fontsize=8, color=MUTED, style='italic')
roles = list(split['physical_group_starts'])
for i, role in enumerate(roles):
    for s in split['physical_group_starts'][role]:
        ax.add_patch(plt.Rectangle((s, len(roles) - 1 - i - .32), 72, .64, color=ROLE_BAR[role], zorder=3))
labels = {'fit': 'FIT', 'calibration': 'CALIBRATION', 'development': 'DEVELOPMENT\n(Ch. 2–11, dev. evidence)',
          'test': 'TEST (locked)\n(held-out test only)'}
ax.set_yticks(range(len(roles)), [labels[r] for r in roles][::-1])
for t, r in zip(ax.get_yticklabels(), roles[::-1]):
    t.set_color(ROLE_BAR[r] if r in ('test', 'development') else INK); t.set_fontweight('bold' if r == 'test' else 'normal')
ax.set_ylim(-.6, 4.5); ax.set_xlim(0, 8760); ax.grid(axis='y', visible=False)
ax.set_xticks(np.arange(0, 8760, 730) + 365, list('JFMAMJJASOND')); ax.tick_params(axis='x', length=0)
ax.set_xlabel('month of 2018 (each bar is one 72-h physical window)')
ax.set_title('Physical windows by role: the test windows never appear in the development campaign')
number = save(fig, 'data_split'); plt.show()
caption(number, 'Two windows per season and role, so every role covers heating, cooling and shoulder seasons. The cell '
        'asserts that the split still disables test access and that none of the eight test windows occurs in the '
        f'{len(frame):,} development runs.')
print('Development windows:', used)
print('Test windows (held-out test only):', split['physical_group_starts']['test'])
print('Development houses:', frame['building'].nunique(), '| climates:', sorted(frame['climate'].dropna().unique()))
''')

outcome(key='The development campaign uses only the eight development windows; the eight test windows and three test '
            'houses appear only in the held-out test and its follow-ups.',
        interpretation='Every chapter therefore reports two kinds of evidence and labels them: **held-out** results, which '
                       'are unbiased for the frozen hypotheses, and **development** results, which show direction and '
                       'mechanism but are optimistic because the same windows informed the design.',
        caveats='Later follow-up studies (Jev, comfort handler, Kalman filter, backbones) reuse the eight test windows '
                'with fresh random seeds under their own freezes; they are labelled accordingly.')

card('1.4', 'Episodes, cohorts and conditions',
     question='What is one experimental episode, and when does a method take control?',
     why='The two cohorts ask different questions: can the agent recover a house that is already in trouble '
         '(handover), and can it manage the fault from its first hour (onset)?',
     setup='Each episode simulates 32 local hours. Hours 0–13 warm up the plant model; control starts at hour 14 '
           '(18 controlled hours). The fault starts at hour 16. In the **handover cohort** an evaluator-only fallback '
           'controller runs until hour 19 (onset + 3 h) and every method takes over the identical, digest-certified '
           'state. In the **onset cohort** the method is in control throughout. Recovery must be verified over 3 '
           'consecutive hours before the cutoff.',
     read='Schematic of one episode on the local-hour axis, with the two cohorts drawn as separate rows.')

code(r'''
fig, ax = plt.subplots(figsize=(13, 2.9))
ax.set_xlim(-0.5, 32.5); ax.set_ylim(-0.45, 3.35); ax.axis('off')
for y, name, start in ((2.2, 'Onset cohort (co-primary)', 14), (0.9, 'Handover cohort (primary)', 19)):
    ax.text(-0.4, y + 0.42, name, fontsize=8.8, fontweight='bold', va='bottom')
    ax.add_patch(plt.Rectangle((0, y), 14, .32, color='#E3E3E3'))
    if start > 14:
        ax.add_patch(plt.Rectangle((14, y), start - 14, .32, color='#BFC7CF'))
        ax.text((14 + start) / 2, y + .16, 'fallback prefix', ha='center', va='center', fontsize=7)
    ax.add_patch(plt.Rectangle((start, y), 32 - start, .32, color=OURS, alpha=.85))
    ax.text((start + 32) / 2, y + .16, 'method in control', ha='center', va='center', fontsize=7.5, color='white', fontweight='bold')
    ax.text(7, y + .16, 'warm-up (history only)', ha='center', va='center', fontsize=7)
for x, label, color in ((14, 'control\nstarts', INK), (16, 'fault\nonset', '#B00020'), (19, 'handover\n(onset + 3 h)', INK),
                        (29, 'recovery\ncutoff', INK), (32, 'end', INK)):
    ax.vlines(x, 0.45, 2.75, color=color, linewidth=1.1, linestyles='--' if x != 16 else '-')
    ax.text(x, 0.38, label, ha='center', va='top', fontsize=7.4, color=color)
ax.annotate('', xy=(32, 3.15), xytext=(29, 3.15), arrowprops=dict(arrowstyle='<->', color=MUTED))
ax.text(30.5, 3.22, '3-h verification', ha='center', fontsize=7, color=MUTED)
ax.set_title('One episode (local hours) and the two evaluation cohorts')
number = save(fig, 'episode_timeline'); plt.show()
caption(number, 'Schematic. The handover cohort starts every method from the same certified state 3 h after the fault; the '
        'onset cohort lets each method act from the first faulty hour. The recovery cutoff is 3 h before the end, so a '
        'recovery must hold for the full 3-h verification window.')
''')

md(r'''
**Conditions.** *Clean*: exact sensors and models. *Realistic* (confirmatory): low sensor noise + device Twin mismatch +
a plant–Twin thermal bias calibrated on FIT windows (one-hour Twin error about 0.38 °C). The robustness chapter adds
low and high sensor noise, device Twin mismatch and plant–Twin thermal mismatch on their own.

**Scenarios.** Single equipment faults (HVAC heating/cooling capacity, EV charging power, battery discharge power,
capacity and efficiency, PV output), off-catalogue severities, simultaneous and cascading faults, intermittent faults,
an out-of-catalogue temperature-sensor bias, forecast errors, preference drift and delivery failures, plus healthy controls.

## 1.5 Statistical analysis

* **Pairing.** Every method runs on identical (house, window, seed, scenario, condition) episodes, so every
  comparison is a paired difference.
* **Inference unit: the physical window.** Seeds, scenarios and repeated model calls are nested in it. Intervals are
  95% percentile bootstrap intervals that resample windows (one house) or houses then windows (several houses);
  4,000 resamples in development, 10,000 in the frozen held-out analysis.
* **Multiplicity.** H1 is tested alone (one-sided). H2a, H2b, H2c, H3 and H4 form one Holm-corrected family at α = 0.05.
* **Development results are estimates**, not tests: they show direction and size, and were used to design the protocol.
''')

card('1.6', 'Experiment map: what was run',
     question='Which studies were run, on which methods, and how much evidence does each carry?',
     why='The map shows which chapter rests on which study, and that every comparison is a full cross of methods '
         'with the same episodes.',
     setup='All assigned development runs (main campaign and the ablation-completion campaign), counted per study and method. '
           'Studies are grouped by the chapter that reports them; methods by role.',
     read='Cell value = number of runs (colour on a log scale). Empty cells are combinations the study does not include.')

code(r'''
STUDY_GROUP = [  # (study, purpose, chapter)
    ('handover_v3', 'primary cohort, 10 houses, clean + realistic', 'Ch. 2–3'),
    ('main', 'onset cohort, clean', 'Ch. 2–3'), ('realistic', 'onset cohort, realistic', 'Ch. 2–3'),
    ('houses', 'onset cohort, nine further houses', 'Ch. 2'), ('adaptive', 'adaptive model (H2c)', 'Ch. 3'),
    ('h4', 'active probing (H4)', 'Ch. 4'), ('hs1', 'look-ahead, conditional plans (H-S1)', 'Ch. 6'),
    ('ablation', 'component ablations, onset', 'Ch. 7'), ('ablation_handover', 'ablations, handover cohort', 'Ch. 7'),
    ('ablation_robustness', 'ablations, degraded conditions', 'Ch. 7'), ('ablation_houses', 'ablations, nine houses', 'Ch. 7'),
    ('paper_baselines', 'El Makroum, LA-UPAHEM (adapted)', 'Ch. 8'),
    ('robustness', 'noise, Twin and thermal mismatch', 'Ch. 9'), ('sensor_aware', 'sensor-aware SCM calibration', 'Ch. 9'),
    ('onset', 'fault-timing sensitivity', 'Ch. 10'), ('tariff', 'tariff look-ahead vs one-hour planner', 'Ch. 10')]
COLS = ['full', 'full_robust', 'full_causal', 'full_active', 'full_lookahead', 'full_conditional', 'no_twin_ranking',
        'diagnosis_free', 'optimizer_only', 'bayesian_diagnosis', 'rule_diagnosis', 'dbn_diagnosis', 'eecl_diagnosis',
        'agentic_fdd_diagnosis', 'adaptive_model', 'rule_based', 'el_makroum', 'la_upahem', 'oracle_witness']
matrix = frame.pivot_table(index='study', columns='method', values='id', aggfunc='size')
matrix = matrix.reindex(index=[s for s, *_ in STUDY_GROUP if s in matrix.index], columns=[c for c in COLS if c in matrix.columns])
fig, ax = plt.subplots(figsize=(15, 7.2))
logv = np.log10(matrix.astype(float))
image = ax.imshow(logv.to_numpy(), cmap=SEQUENTIAL, aspect='auto', vmin=0.8, vmax=np.nanmax(logv.to_numpy()) * 1.05)
rgba = image.cmap(image.norm(np.nan_to_num(logv.to_numpy(), nan=0)))
for i in range(matrix.shape[0]):
    for j in range(matrix.shape[1]):
        v = matrix.iat[i, j]
        if pd.notna(v):
            lum = 0.299 * rgba[i, j, 0] + 0.587 * rgba[i, j, 1] + 0.114 * rgba[i, j, 2]
            ax.text(j, i, f'{int(v):,}', ha='center', va='center', fontsize=6.6, color='white' if lum < .5 else INK)
purpose = {s: p for s, p, _ in STUDY_GROUP}
chap = {s: c for s, _, c in STUDY_GROUP}
ax.set_yticks(range(matrix.shape[0]), [f'{chap[s]}  {s}  ·  {purpose[s]}' for s in matrix.index], fontsize=8)
ax.set_xticks(range(matrix.shape[1]), label_methods(matrix.columns), rotation=40, ha='right', fontsize=8)
style_method_ticks(ax, list(matrix.columns), axis='x')
for j, m in enumerate(matrix.columns):
    ax.add_patch(plt.Rectangle((j - .5, -1.15), 1, .5, color=mcolor(m), clip_on=False))
prev = None
for i, s in enumerate(matrix.index):
    if prev is not None and chap[s] != prev:
        ax.axhline(i - .5, color=INK, linewidth=.8)
    prev = chap[s]
ax.set_ylim(matrix.shape[0] - .5, -1.2)
ax.grid(False)
for s in ax.spines.values():
    s.set_visible(False)
total = int(np.nansum(matrix.to_numpy()))
ax.set_title(f'Experiment map: {total:,} development runs by study and method', pad=14)
role_legend(ax, ['ours', 'variant', 'ablated', 'diagnoser', 'conventional'], loc='upper center',
            bbox_to_anchor=(0.45, -0.32), ncol=5)
number = save(fig, 'experiment_map'); plt.show()
caption(number, 'Rows: studies, grouped by the chapter that reports them (horizontal rules separate chapters). Columns: methods; '
        'the coloured strip on top gives each method\'s role. The oracle witness runs in every study only to label which '
        'episodes are recoverable. The held-out campaign (Appendix B) repeats the handover and onset designs on the test '
        f'windows and houses ({len(held):,} runs).')
design = frame.groupby('study').agg(runs=('id', 'size'), methods=('method', 'nunique'), scenarios=('scenario', 'nunique'),
                                    windows=('window', 'nunique'), seeds=('seed', 'nunique'), houses=('building', 'nunique'),
                                    conditions=('condition', lambda c: ', '.join(sorted(c.dropna().unique()))))
design.insert(0, 'purpose', pd.Series(purpose))
design.reindex([s for s, *_ in STUDY_GROUP if s in design.index])
''')

outcome(key='The development evidence comes from 16 studies; the primary study `handover_v3` alone is a full cross of '
            '15 methods × 17 scenarios × 8 windows × 2 seeds × 2 conditions × 10 houses (81,600 runs).',
        interpretation='Because every study crosses methods with identical episodes, each method comparison is paired, which '
                       'is why the analysis uses paired differences and a window-cluster bootstrap rather than unpaired means.',
        caveats='The four `ablation_*` studies were added after the confirmatory test (ablation-completion campaign); they '
                'are development evidence only.')

card('1.7', 'Run completion and safety across the campaign',
     question='Did every assigned run complete, and did any method violate a physical or authority limit?',
     why='Missing or crashed runs would bias paired comparisons; a safety violation would disqualify a method regardless '
         'of its recovery.',
     setup='All development runs; violations counted per controlled hour from the runtime\'s independent checks.')

code(r'''
completion = (frame.groupby(['study', 'status']).size().unstack(fill_value=0).assign(assigned=lambda t: t.sum(axis=1)))
safety = compared.groupby('method').agg(
    runs=('id', 'size'), not_completed=('status', lambda s: int((s != 'completed').sum())),
    physical_violation_intervals=('physical_violations', 'sum'),
    authority_violation_intervals=('authority_violations', 'sum'),
    fallback_intervals=('fallback_intervals', 'sum'))
safety['fallbacks_per_run'] = safety.fallback_intervals / safety.runs
safety = safety.reindex([m for m in METHOD_ORDER + ['full_lookahead', 'full_conditional', 'el_makroum', 'la_upahem'] if m in safety.index])
safety.index = label_methods(safety.index)
print(f"Development: {len(frame):,} assigned runs, {int((frame.status != 'completed').sum())} not completed; "
      f"{int(compared.physical_violations.sum())} physical and {int(compared.authority_violations.sum())} authority violation "
      f"intervals in {len(compared):,} compared runs.")
held_compared = held[held.method != 'oracle_witness']
print(f"Held-out: {len(held):,} assigned runs, {int((held.status != 'completed').sum())} not completed; "
      f"{int(held_compared.physical_violations.sum())} physical and {int(held_compared.authority_violations.sum())} authority "
      f"violation intervals.")
display(completion)
safety.round(2)
''')

outcome(key='Every development run completed, and no method produced a physical or authority violation in any development '
            'or held-out run. Methods differ in how often they lean on the safety net (fallbacks per run), not in safety.',
        interpretation='Safety is guaranteed by the independent gate for every arm, so the comparisons in later chapters are about '
                       'recovery, comfort and cost. The rule-based HEMS and the adapted literature controllers fall back about '
                       'ten times more often per run than the workflow arms: a controller without a fault model relies on the '
                       'safety net far more often.',
        caveats='Two held-out runs of supplementary diagnosers failed on a transient file-read error; both are infeasible '
                'episodes outside the recovery denominator (Appendix B).')

md(r'''
## 1.8 The held-out confirmatory test: how it was protected

1. The confirmatory analysis script (`scripts/simulation/analyze_heldout.py`) was written and dry-run on development data.
2. The researcher approved the protocol on 2026-12-05. `configs/simulation/protocol_freeze_v1.json` records the SHA-256
   of 32 protocol files (configurations, cohort rules, scorer, campaign and analysis scripts) and was committed
   **before** any test-window run.
3. The runtime refuses every test window and test house unless that manifest is present, approved and unmodified.
4. The test houses were calibrated by the frozen per-house rules on their own fit and calibration windows; then the
   held-out campaign `heldout_v1` ran the development design unchanged.

**Frozen decision rules.** H1: one-sided p < 0.05 (10,000 window-cluster resamples). H2a–H4: Holm-adjusted p < 0.05.
Onset cohort: co-primary, reported beside H1 and never pooled. House-level and clean-condition results: estimates only.
Later follow-up studies (H5 and the robustness fixes) were frozen separately before their own held-out runs.
''')
