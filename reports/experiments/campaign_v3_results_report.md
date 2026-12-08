# Development campaign v3 — results report

*Recorded 2026-12-05; held-out section added 2026-12-06. Sections 1–7 are development evidence from campaign v3
(development windows only). **Section 0 is the confirmatory result**: the pre-registered test on the 8 held-out test
windows and three held-out test houses, run after the P8 protocol was frozen and committed (`protocol_freeze_v1`).
Both campaigns use the scripted LLM stand-in; live models appear only in Section 7.*

Full analysis, tables and figures: [notebooks/HEMS_Final_Results.ipynb](../../notebooks/HEMS_Final_Results.ipynb)
(executed, 0 errors). Figures: [figures/](figures/).

## 0. Held-out confirmatory test (protocol_freeze_v1)

**Order of events.** These steps are provable from Git history:
1. The frozen analysis script was written and dry-run on development data: fc195a4.
2. The protocol freeze was approved by the researcher on 2026-12-05 and committed before any test-window run: d4465ab.
   It hash-locks 32 files, and the runtime refuses held-out runs if any of them changes.
3. The test-house calibrations and the held-out handover cohort were committed: 1d93ec0.
4. Campaign `heldout_v1` then ran 78,720 runs: 15 methods, 4 houses, 8 test windows and 2 seeds. It covered the handover
   cohort (clean and realistic) and the onset cohort (realistic and clean).

Two runs did not complete: supplementary DBN/EECL reruns that hit a transient file-read error. Both are infeasible episodes,
outside every recovery denominator. No episode is unassessed.

Results: [heldout_v1_confirmatory.md](heldout_v1_confirmatory.md) and notebook Part VII.

| Hypothesis (realistic handover cohort, reference house, 141 recoverable episodes) | Held-out estimate (95% CI) | p | Frozen verdict |
|---|---|---|---|
| **H1** full − diagnosis-free | **+0.255 (+0.155 to +0.351)** | one-sided < 0.0001 | **supported** |
| H2a full − rule diagnosis | +0.255 (+0.155 to +0.351) | Holm < 0.0001 | supported |
| H2b full − Bayesian diagnosis | +0.035 (−0.091 to +0.197) | Holm 0.78 | not supported |
| H2c full − adaptive model | +0.298 (+0.070 to +0.512) | Holm 0.017 | supported |
| H3 full − no Twin ranking | +0.035 (0.000 to +0.090) | Holm 0.29 | not supported |
| H4 active − passive (probe-eligible) | 0.000 | Holm 1.00 | not supported |
| H1 onset cohort (co-primary, 191 episodes) | **+0.236 (+0.192 to +0.287)** | one-sided < 0.0001 | **supported** |

**Estimation only:**
* All four houses, realistic (two-stage bootstrap): +0.193 (+0.100 to +0.272).
* Per house: VT +0.268, CA test house +0.137, TX +0.075 (TX interval touches 0; 3 windows).
* Clean condition: +0.267.
* Full vs diagnosis-free on all fault episodes: comfort −3.48 °C·h, cost +0.46 per episode.
* Safety: 0 physical and 0 authority violations.

**Recovery by method (primary cohort):**

| Method | Verified recovery |
|---|---|
| Robust when uncertain | 99.3% |
| Full workflow | 94.3% |
| Bayesian diagnoser | 90.8% |
| Diagnosis-free | 68.8% |
| Adaptive model | 64.5% |
| Rule-based HEMS | 15.6% |

**Changes from development:**
* The onset co-primary and H2c became significant.
* Every hypothesis supported in development was confirmed.

**Disclosed deviation.** The per-house fit of the three reference-paper diagnosers (DBN, EECL, Agentic FDD) had not been run
for the test houses, so their 11,808 test-house runs stopped at start-up.
* The fit was made by the same rules on the test houses' fit and calibration windows. It is stored in
  `reference_diagnosers_v1_test.json`; the frozen file is unchanged (a1b522c).
* The runs were rerun under the frozen rerun rule, logged in [heldout_v1_reruns.json](heldout_v1_reruns.json), with the
  originals kept.
* These diagnosers are not in the confirmatory family.

## 1. What was run

| Item | Value |
|---|---|
| Campaign | `campaign_v3`, plan v2, 13 studies, code `b092e2b` (clean tree), 14 workers |
| Runs | **170,176 assigned, 170,176 completed, 0 failed**; 817,152 diagnosed post-onset hours |
| Wall time | 9 h 44 min (2026-12-04 15:16 → 2026-12-05 01:00) |
| Studies | main 5,376 · robustness 14,080 · sensor_aware 1,536 · onset 288 · tariff 96 · hs1 1,280 · h4 640 · adaptive 384 · ablation 6,912 · realistic 5,760 · paper_baselines 3,840 · handover_v3 81,600 · houses 48,384 |
| Data | 10 development houses (3 climates), development windows, seeds 2022/2023 |
| Inference | paired differences, 95% window-cluster bootstrap (4,000 resamples; two-stage houses → windows across houses); Holm preview over H2a–H4 |
| Counterfactual replay | P8.14, 3-h horizon, 64 episodes, 856 decision hours |
| Live models | repeatability for 6 backbones; live H1 replication with gpt-6-luna, 80/80 runs (Section 7) |

Compact tables committed with this report (the raw 170k run files stay in `outputs/`, git-ignored):
`campaign_v3_runs.csv.gz` (one row per run), `campaign_v3_diagnosis.csv.gz` (one row per diagnosed hour),
`campaign_v3_extras.json` (trajectories, action-change shares, plan-stop reasons, code version),
`counterfactual_replay.json`, `live_h1_gpt-6-luna_hierarchical.csv`.

## 2. Primary endpoint — H1 on the neutral handover cohort v3

![Primary recovery](figures/04_primary_handover_recovery.png)

Reference house, recoverable episodes (oracle witness), verified recovery by the cutoff (P8.12 scorer):

| Condition | Full workflow | Diagnosis-free | Difference (full − DF) | 95% CI | Pairs / windows |
|---|---|---|---|---|---|
| Realistic (confirmatory) | 0.989 | 0.761 | **+0.228** | 0.114 to 0.304 | 92 / 5 |
| Clean | 0.986 | 0.733 | +0.252 | — | 210 / 8 |
| All 10 houses, realistic | 0.990 | 0.851 | +0.140 | 0.083 to 0.196 | 917 / 10 houses |
| All 10 houses, clean | 0.979 | 0.714 | +0.265 | 0.235 to 0.291 | 2,210 / 10 houses |
| Already violating at handover (realistic) | 0.985 | 0.746 | +0.239 | 0.071 to 0.315 | 67 |

Holm preview of the confirmatory family (realistic, handover cohort):

| Hypothesis | Contrast | Estimate | 95% CI | p (Holm) | Reading |
|---|---|---|---|---|---|
| H1 | full − diagnosis-free | +0.228 | 0.114 to 0.304 | 0.0008 (one-sided, unadjusted) | supported (development) |
| H2a | full − rule diagnosis | +0.228 | 0.114 to 0.304 | 0.004 | supported |
| H2b | full − Bayesian diagnosis | −0.011 | −0.029 to 0.000 | 1.0 | **not supported** (Bayesian ≥ full) |
| H2c | full − adaptive model | +0.163 | 0.000 to 0.307 | 0.30 | not significant |
| H3 | full − no Twin ranking | 0.000 | 0 to 0 | 1.0 | **no effect** |
| H4 | active − passive | 0.000 | 0 to 0 | 1.0 | **no effect** |

![Primary contrasts](figures/05_primary_contrasts_realistic.png)

**Co-primary onset cohort** (time zero = fault onset, realistic): full 0.831, diagnosis-free 0.746 — the recovery
difference is not significant (−0.085, CI −0.286 to 0.216), while comfort still favours the full workflow by
4.66 °C·h (CI 3.63 to 5.45). Full + *robust when uncertain* reaches 1.000 and Bayesian diagnosis 0.993.

## 3. Diagnosis (H2, P8.2, P8.3)

| Condition | Method | Coverage | Accuracy when emitted | ECE | False-alarm rate |
|---|---|---|---|---|---|
| Clean | **Full workflow (SCM)** | 0.80 | **0.751** | **0.227** | 0.000 |
| Clean | Bayesian | 0.81 | 0.551 | 0.336 | 0.000 |
| Clean | DBN (ref. paper) | 0.98 | 0.574 | 0.401 | 0.078 |
| Clean | EECL (ref. paper) | 1.00 | 0.417 | 0.497 | 0.000 |
| Clean | Agentic FDD (ref. paper) | 0.88 | 0.468 | 0.484 | 0.082 |
| Realistic | Full workflow (SCM) | **0.02** | 0.139 | 0.974 | 0.023 |
| Realistic | **Bayesian** | **0.64** | **0.525** | **0.335** | 0.059 |
| Realistic | DBN | 0.00 | — | 0.629 | 0.000 |
| Realistic | EECL | 0.91 | 0.107 | 0.805 | 0.910 |

Cascading faults separate methods most (verified recovery: diagnosis-free and DBN 0.12, full 0.88,
Bayesian and robust 1.00). On the out-of-catalogue temperature-sensor bias, EECL names an equipment fault in
99% of hours; the SCM withholds in 77% (clean) to 98% (realistic) of hours.

## 4. Ablations (P8.8) and robustness (P8.9)

![Ablations](figures/11_ablations_realistic.png)

| Ablation (realistic) | Δ verified recovery | 95% CI | Δ comfort °C·h | Δ cost |
|---|---|---|---|---|
| Open-loop (unsynchronised) Twin | **−0.162** | −0.289 to −0.010 | +6.44 | −0.53 |
| + D2 diagnosis check | −0.049 | −0.091 to −0.013 | +0.59 | +3.11 |
| Robust arm without abstention | −0.155 | −0.402 to 0.000 | +1.28 | −0.71 |
| + D2, no abstention | +0.063 | −0.026 to 0.236 | +0.38 | +0.29 |
| No confounded-state handling | 0.000 | 0 to 0 | 0.00 | 0.00 |
| Blocking gate (full workflow) | 0.000 | 0 to 0 | 0.00 | 0.00 |
| Blocking gate (rule-based HEMS) | +0.380 | 0.089 to 0.658 | −14.00 | +1.13 |

Verified recovery by condition (reference house, recoverable episodes):

| Method | Clean | Noise low | Noise high | Twin mismatch | Plant thermal mismatch | Realistic |
|---|---|---|---|---|---|---|
| Full workflow | 1.000 | 0.909 | 0.905 | 1.000 | 1.000 | 0.811 |
| Full + robust when uncertain | 1.000 | 0.838 | 0.750 | 1.000 | 0.991 | **1.000** |
| Bayesian diagnosis | 1.000 | 0.948 | 0.869 | 1.000 | 1.000 | 0.992 |
| Diagnosis-free | 0.757 | 0.675 | 0.774 | 0.786 | 0.647 | 0.705 |
| Adaptive model (no SCM) | — | 0.825 | 0.833 | 1.000 | 0.777 | 0.787 |

Sensor-aware SCM calibration: full workflow 0.909 → 0.955 (low noise), 0.905 → 0.845 (high noise); robust arm
0.838 → 0.948 and 0.750 → 0.881.

## 5. Baselines, generalisation and other studies

* **Paper baselines (adapted, 10 houses, clean)**: El Makroum verified recovery 0.090 vs full 1.000 (−0.910,
  CI −0.969 to −0.847), comfort +21.7 °C·h, cost −1.16; LA-UPAHEM 0.101 (−0.843, CI −0.912 to −0.769), comfort
  +72.7 °C·h, EV shortfall 0, cost −1.95 (CI includes 0). *Audit fix 2026-12-05 (commit c920cdf):* the first
  execution held LA-UPAHEM idle in ~49% of controlled hours (its saturating storage requests made the whole
  command unpredictable to the gate), giving an artificial +9.4 kWh EV shortfall, +82.0 °C·h and −5.96 cost; the
  adapter now drops only the saturating storage part and all 1,920 LA-UPAHEM runs were re-executed (pre-fix runs
  kept in `outputs/campaign/campaign_v3_la_upahem_pre_fix_20261205/`). LA-UPAHEM's actors were already poor on
  calibration windows; read with
  [LA_UPAHEM_ADAPTATION.md](../../docs/research/LA_UPAHEM_ADAPTATION.md) and [BASELINE_FIDELITY.md](../../docs/research/BASELINE_FIDELITY.md).
* **Houses**: full workflow 0.96–1.00 in every house; diagnosis-free −0.257 overall (each climate −0.24 to −0.27).
* **Adaptive model (H2c)**: −0.056 (clean), −0.223 (plant thermal mismatch), −0.028 (realistic) vs full; better
  comfort under Twin mismatch (−2.6 °C·h).
* **H4 active probing**: no effect; only 20 of 256 high-noise runs issue any probe.
* **H-S1 conditional plans**: no recovery gain; cost +0.44 (clean).
* **Tariff look-ahead**: cost 14.43 → 13.43, peak import 13.7 → 6.8 kWh (full workflow).
* **Fault timing**: diagnosis-free comfort penalty 2.8 → 2.2 → 1.3 °C·h for onsets at 16/20/24 h.
* **Safety**: 0 physical and 0 authority violation intervals in all 170,176 runs.
* **Counterfactual replay (P8.14)**: zero regret in 91.6% of 856 decision hours; 17.7% of command changes
  avoidable; weakest scenario heating_capacity_065 (68.3% zero regret, 30.1% avoidable).
* **Overhead**: 127 ms per controlled hour for the full workflow (scripted model), 576 ms with 3-h look-ahead.

![Houses](figures/14_houses_h1.png)

## 6. Deductions

1. **H1 holds on the approved primary cohort** and generalises across 10 houses and 3 climates, including
   episodes that are already violating at handover.
2. **The mechanism is not correct named diagnoses.** Under realistic noise the SCM names a cause in 2% of hours,
   and rule/DBN/optimizer-only arms collapse to exactly the diagnosis-free numbers. The gain comes from planning
   over the SCM posterior while it withholds a cause — the contribution should be framed as
   *uncertainty-aware causal planning*.
3. **H1 is cohort-dependent**: no significant recovery advantage on the onset cohort under realistic noise.
4. **A Bayesian diagnoser matches or beats the SCM** in every robustness condition; H2b fails in the reverse
   direction. *Robust when uncertain* is the most consistent full-workflow variant.
5. **Twin synchronisation is essential; the Twin ranking (H3), active probing (H4), D2, confounded-state
   handling and conditional plans add nothing or hurt.** These negative results should be reported.
6. **The SCM is best calibrated on clean data but collapses under sensor noise** — the main technical weakness.
7. **The safety layer is never breached**; the blocking gate matters only for the weak rule-based controller.
8. **The live LLM reproduces H1**: gpt-6-luna in both arms gives +0.250 verified recovery (CI 0.129 to 0.341), the same as the scripted stand-in.

## 7. Live-model evidence

* **Connectivity**: all five GapGPT models answered after the first recharge (2026-12-05 ~00:55); the balance ran
  out at ~01:55 and was recharged again before 11:06, after which the remaining live work was completed.
* **Live H1 replication (gpt-6-luna in both arms, hierarchical, handover cohort v3, reference house, clean)**:
  80 of 80 runs (40 episodes × 2 arms), 1,956 model events, 0 calls refused.

  | Contrast (full − diagnosis-free) | Pairs | Live | 95% CI | Scripted, same episodes |
  |---|---|---|---|---|
  | Verified recovery (recoverable) | 32 | **+0.250** | 0.129 to 0.341 | +0.250 |
  | Comfort °C·h | 40 | −2.51 | −3.76 to −1.21 | −2.37 |
  | Cost | 40 | +0.31 | 0.20 to 0.43 | +0.26 |

  Live and scripted verified recovery agree in all 80 runs. **The live model reproduces the H1 result** on this
  development sample (one backbone, one house, 40 episodes). Two runs each had one provider-unavailable call
  (0.1% of calls), handled by the fallback. Table: [live_h1_gpt-6-luna_hierarchical.csv](live_h1_gpt-6-luna_hierarchical.csv).
* **Repeatability** (2 pilot episodes × 3 repeats, current prompt; all six backbones complete):

  | Model | Decision agreement across repeats | Provider-unavailable share |
  |---|---|---|
  | gemini-3.8-flash | 0.97 | 0.5% |
  | typesafe/jev-1.14 | 0.94 | 0% |
  | gpt-6-luna | 0.89 | 0% |
  | gapgpt-qwen-3.6 | 0.83 | 0% |
  | claude-sonnet-5-5 | 0.69 | 3.9% |
  | gapgpt-deepseek-v4.1-flash | 0.64 | 10.4% |

  No live run caused a safety violation. Summary: [live_models_summary.json](../setup/live_models_summary.json).
  Repeats first recorded after the balance ran out (fallback only) are kept for the audit trail in
  [reports/setup/live_quota_exhausted_20261205/](../setup/live_quota_exhausted_20261205/) and were replaced by reruns.

## 8. Limitations

* Sections 1–7 use development windows only and are optimistic for that reason. Section 0 removes the bias for the frozen
  hypotheses; ablations, robustness conditions and literature comparisons remain development evidence.
* The primary held-out test uses the reference house, which was a development house; only its windows are new. H2b, H3 and H4 are
  underpowered at 8 windows (decision 2026-12-01).
* Scripted LLM stand-in for the campaign; the live replication uses one backbone on 40 episodes.
* Reference-house contrasts rest on 5–8 physical windows; several CIs touch zero.
* Simulation only (CityLearn 3.2.0, synthetic faults); plant–Twin mismatch is a calibrated thermal bias.
* Ceiling results: the Jev held-out test (H5) and the P8.11 backbone comparison have every arm at or near full
  recovery, so they exclude a loss larger than the 5-point margin but cannot show that no small loss exists. The P8.11
  subset is 14 of 16 battery-fault episodes with 12 recoverable pairs (low power).
* High-noise recovery of `full` varies strongly between held-out seed sets on the same 8 windows (0.75, 0.58 and 0.47 for
  seeds 2024/2025, 2026/2027 and 2028/2029), so single-seed-set noise results are imprecise; the filter + margin gain
  (Section 10.6) was confirmed on one seed set.
* Per-house SCM calibrations were fitted on clean calibration windows only; under noise they trade abstention for false
  alarms (Section 10.8).
* Not evaluated (out of scope, Section 10.8): the end-to-end language interface (experiments start from confirmed
  contracts) and prevention before a fault causes a violation.
* The Kalman filter + margin (Section 10.6) was confirmed on the same 8 test windows as earlier tests (new seeds) and is
  an opt-in extension; the confirmatory family in Section 0 uses the method without it.
* Strict comfort endpoint: about half of the realistic-condition loss on the development onset cohort is sub-0.01 °C excursions (Section 10.2).
* Part IX / Section 11 live studies use one model, one house, the clean condition and development windows.
* Adapted literature baselines are not the original papers' numbers; LA-UPAHEM runs carry the post-audit code
  version (c920cdf), the rest of the campaign b092e2b (the change touches only that controller's path).
* No oracle labels for paper-baseline runs on the 9 non-reference houses under the realistic condition (the
  houses study is clean only); those realistic recovery contrasts use the reference house alone. The tariff study
  is compared on cost only.

## 9. Task status

| Task | Status after v3 and the held-out test |
|---|---|
| P7.9 | **Done** — gates frozen, development comparison and fresh-seed held-out test (Section 10.5) |
| P7.19, P7.20 | Open (platform work, excluded for now) |
| P8.1 | **Done** — protocol frozen, approved and committed before held-out execution (Section 0) |
| P8.4 | **Done** (null result) — H4 on the probe-eligible cohort under the frozen policy, held-out |
| P8.10, P8.13 | **Done** — H1–H4 family and H5 (Jev) frozen before and executed on held-out data |
| P8.2 | **Done** — confirmatory H2 recovery family (Section 0); held-out diagnostic accuracy, coverage, false alarms and calibration (Section 10.8) |
| P8.5 | **Done** — recovery, safety, cost and comfort held-out (Section 0); unnecessary interventions by frozen replay, held-out 17.5% avoidable (Section 10.8) |
| P8.9 | **Done** — development drop explained (two window-seed pairs + strict endpoint); comfort handler tested on fresh held-out seeds (recovery not improved, comfort improved; Section 10.2); Kalman filter + uncertainty margin raises high-noise recovery on fresh held-out seeds (0.47 → 0.77; Section 10.6) |
| P8.3 | **Done** — single, simultaneous, cascading and intermittent causes on held-out data (Section 10.8) |
| P8.14 | **Done** — replay settings frozen (`replay_freeze_v1.json`) and replicated on held-out windows (Section 10.8) |
| P8.15 | **Done** (scoped) — cohorts reported separately with failures retained; language interface end-to-end and prevention out of scope (Section 10.8) |
| P8.8 | Development evidence in this report |
| P8.6 | **Done** (live, development) — Section 10.4 |
| P8.7 | **Done** (live, development) — Section 10.3 |
| P8.11 | **Done** (reduced) — held-out backbone comparison, Claude and Gemini vs gpt-6-luna on 16 episodes (amendment 1): non-inferior, at the ceiling (Section 10.7) |
| P8.12 | **Done** — formula scorer used for every run; hand-calculated fixtures for every listed case, including empty denominators (`tests/simulation/test_scorer.py`) |
| P9.x | Open; this report and the notebook feed P9.5/P9.6 |

## 10. Follow-up studies after the confirmatory test (development data, added 2026-12-06)

These studies ran after the held-out test and change no confirmatory verdict. They use development, fit or calibration
windows only. Notebook Part IX has the tables and figures 22–25.

**10.1 Completed ablation study (P8.8).** `run_ablation_v2.py` ran every ablation arm on the primary handover cohort
(clean and realistic), the five robustness conditions and the nine development houses: 45,968 runs, 0 failures.
Verified recovery on recoverable episodes:

| Arm | Handover clean (210) | Handover realistic (92) | Noise high (84) | Twin mismatch (28) | 9 houses realistic (825) |
|---|---|---|---|---|---|
| full (reference) | 0.986 | 0.989 | 0.905 | 1.000 | 0.990 |
| unsynchronised Twin | 0.848 | 0.728 | 0.571 | 0.857 | 0.686 |
| full + D2 routing | 0.981 | 0.989 | 0.536 | 0.071 | 0.978 |
| full + D2, no abstention | 1.000 | 0.989 | 0.869 | 0.786 | 0.989 |
| full robust (reference) | 0.981 | 1.000 | 0.750 | 1.000 | 0.990 |
| full robust, no abstention | 1.000 | 0.989 | 0.905 | 1.000 | 0.989 |
| conditional plan | 1.000 | 0.989 | 0.881 | 1.000 | 0.976 |
| diagnosis-free (reference) | 0.733 | 0.761 | 0.774 | 0.786 | 0.861 |
| rule-based HEMS → with blocking gate | 0.029 → 0.733 | 0.120 → 0.761 | 0.226 → 0.762 | 0.000 → 0.893 | 0.242 → 0.848 |

Twin state synchronisation is the most important single component. D2 routing sends abstaining hours to the fallback
and is costly under noise and device mismatch; removing abstention recovers most of that loss. *Fix (2026-12-07,
opt-in `run_home(d2_abstention='replan')`):* an unusable diagnosis (D2 answers abstain, or the queried diagnosis
abstains or reports an unknown cause) now replans from candidates ranked without relying on it, instead of sending the
hour to the fallback. On the 1,184 recoverable D2 ablation episodes it restores the D2 workflow to the level of `full`
without D2 in every condition (Twin mismatch 0.071 → 1.000, high noise 0.536 → 0.905, low noise 0.857 → 0.909,
realistic 0.782 → 0.831; difference from `full` 0.000 everywhere, +0.01 on the handover cohorts;
`tune_d2_policy.py`, `d2_policy_dev.json`). The default stays `'fallback'`, so the frozen Jev traces and labels, which
use the original routing, remain reproducible. This is development evidence; D2 is not part of the confirmatory method. The blocking gate changes
nothing for `full` but lifts the rule-based HEMS from near zero to the fallback's level.

**10.2 Realistic-condition drop (P8.9).** `full` recovers 0.83 of recoverable development onset episodes under the
realistic condition (1.00 clean); on the handover cohort and held-out the drop is small (0.99, 0.98). About half is the strict
endpoint (ε_T = 0): a 0.01 °C status tolerance raises it to 0.91 (`tolerance_sensitivity.py`, disclosed post-hoc;
H1 keeps its sign and size at every tolerance). The rest is the planner aiming at the band edge under noise and model
bias. `full_robust` reaches 1.00 there but drops to 0.75 under high noise. A noise-aware comfort handler (opt-in,
`run_home(comfort_handler=...)`, off by default) was evaluated on development data and is reported as a comfort
improvement, not as a recovery fix; it is not part of any reported method.

*Comfort-handler development sweep* (`tune_comfort_handler.py`, `summarize_comfort_handler.py`; 1,306 recoverable
reference-house development episodes per setting, 95% window-cluster intervals). The handler plans against a band
narrowed by k times the spread of recent measured-minus-predicted temperatures (cap 0.3 °C), optionally shifted by
their mean. Margin only (k = 1, no shift): recovery +0.15 [0.00, +0.41] on the realistic onset cohort (0.83 → 0.98)
and +0.16 [0.00, +0.45] in the realistic robustness cohort, but −0.06 [−0.22, 0.00] under low noise and −0.06
[−0.41, +0.20] under high noise, and −0.02 on clean. With the shift (k = 1) or a half margin (k = 0.5) the realistic
gain is smaller (+0.09) and the noise results are roughly neutral. No recovery change is clearly different from zero:
each comes from one or two window-seed pairs in which every scenario flips together (the same winter window, 984 /
2022, is gained under the realistic condition and lost under low noise), because a 3-hour run with no excursion is
close to chance in windows with large hour-to-hour swings. Comfort, by contrast, is lower on average in every
condition for every setting, clearly so (interval below zero) under the realistic condition, low noise and Twin
mismatch (e.g. −0.89 °C·h [−1.32, −0.58] realistic, −1.09 [−1.39, −0.85] low noise, margin only); on clean episodes
the change is negligible (within ±0.05 °C·h).

*Where the gap comes from.* The whole development gap of `full` under the realistic condition (0.83) comes from two
window-seed pairs: winter window 984 / seed 2022 (recovery 0.07; under-heating of up to 2.6 °C, the plant moves about
3 °C per unit of HVAC command in one hour) and spring window 1776 / 2022 (0.33; small excursions on both sides). All
other development pairs recover 1.00. A margin cap of 0.2 °C (instead of 0.3) kept the realistic gain (+0.14) and
removed the low-noise loss, because the narrower 0.4 °C target band had made the one-step planner oscillate between the
band edges (`k1_nobias_cap02`).

*Held-out test (frozen `configs/simulation/handler_freeze_v1.json`).* That setting was frozen with a decision rule and
compared with `full` on the onset cohort of the 8 test windows with fresh seeds 2024/2025, 24 scenarios, four
conditions (4,608 offline runs, none failed; `run_handler_heldout.py`, `analyze_handler_heldout.py`):

| Condition | `full` | + handler | Difference [95% CI] | Comfort °C·h [95% CI] |
|---|---|---|---|---|
| **realistic (primary)** | 0.921 | 0.896 | −0.025 [−0.13, +0.04] | −0.89 [−1.24, −0.61] |
| low noise | 0.850 | 0.983 | +0.133 [+0.01, +0.26] | −0.78 [−0.98, −0.59] |
| high noise | 0.753 | 0.840 | +0.087 [−0.04, +0.28] | −0.85 [−1.22, −0.45] |
| clean | 1.000 | 1.000 | 0.000 [0.00, 0.00] | −0.05 [−0.11, 0.00] |

The primary hypothesis is **not supported**: the handler does not raise realistic-condition recovery on fresh data,
so under the frozen rule it is not adopted. It is non-inferior in the three other conditions and lowers comfort
violations in all four. Its recovery effects change sign between development and held-out data (largest under the
realistic condition in development, under noise here), which confirms that they are driven by a few windows. On fresh
data the gap itself is also smaller than in development: `full` recovers 0.921 under the realistic condition (0.963 on
the original held-out seeds, Section 0) against 0.831 on the development windows. **Conclusion for P8.9:** the
development realistic-condition gap was mostly two difficult window-seed pairs plus the strict endpoint (Section 10.2,
tolerance analysis); the remaining held-out loss (about 8 points) is real, and the comfort handler is a comfort
improvement, not a recovery fix.

**10.3 Direct LLM scheduling vs the orchestrated workflow (P8.7).** Same live model (gpt-6-luna), same 40 handover
episodes, clean condition: verified recovery 0.72 (LLM chooses the commands) vs 1.00 (LLM chooses among Twin-ranked
candidates), difference +0.28 (95% CI +0.13 to +0.44, 32 paired episodes); comfort violation 3.6 vs 2.0 °C·h; 13 vs 24
calls and 15k vs 34k tokens per episode. Diagnosis-free replanning recovers 0.75. (`summarize_live_p87.py`)

**10.4 Live agent topologies (P8.6).** Same model and episodes, both arms: `full` 1.00 and diagnosis-free 0.75 under the
centralised, hierarchical and decentralised topologies alike; 24, 23 and 36 calls per episode. The hierarchical default
is kept.

**10.5 Jev delegation (P7.9, H5).** 96 live Jev episodes on fit and calibration windows, 3,870 decisions labelled by
replay (zero lexicographic regret over 3 h; D5 against the best offered candidate). Frozen gates
(`configs/simulation/jev_gates_v1.json`; ≤10% accepted error, ≥30 accepted, fit then calibration): **D5** gate at
confidence 0 (Jev correct in 93% vs 91% for the Twin's top rank; accepted error 6.9% fit, 6.6% calibration); **D1, D2**
no gate (54% and 59% correct; confidence uninformative). Live development comparison on the 40 live H1 episodes:
Jev at D5 or at D1 keeps recovery at 1.00 (difference 0, CI 0 to 0; non-inferior at −5 points), halves LLM calls and
saves 15–18k LLM tokens per episode while adding 12–13k Jev tokens (`summarize_live_jev.py`). All arms are at the
ceiling, so no loss is shown but a small one cannot be excluded.

*Held-out test (frozen `configs/simulation/jev_freeze_v1.json`, researcher decision "Freeze Jev at D1").* Jev Replace at
D1 with gpt-6-luna at D5 against gpt-6-luna at both points; 64 scenario-stratified handover episodes on the 8 test
windows with fresh seeds 2024/2025 (windows used once by the confirmatory test; new EV contracts and noise draws),
clean condition, reference house; 128 live runs, none failed (`run_jev_heldout.py`, `analyze_jev_heldout.py`). On the
53 oracle-recoverable episodes both arms restore 0.981 (52 of 53; the same episode fails in both): paired difference
0.000, 95% CI 0.000 to 0.000 by window-cluster bootstrap over 8 windows (and by episode bootstrap). LLM tokens fall from
32,675 to 15,543 per episode (−17,132; LLM calls 23.9 → 12.2) while Jev adds 11,849 tokens and 12.2 calls; comfort is
identical (1.58 °C·h) and cost 15.30 vs 15.37. **H5 is supported** by the frozen rule (lower bound above −5 points and
lower LLM tokens). The run stopped once on an exhausted provider quota at call 3,006; the interrupted episode was
discarded and both of the remaining episodes were run after the recharge. The test is again at the recovery ceiling:
it excludes a loss larger than the margin on these episodes, not every small loss.

*What Jev actually decides at D1.* In the live workflow D1 offers two routes (replan, keep the current schedule), and
every model always replans: gpt-6-luna chose replan in 750 of 780 held-out D1 consultations (the other 30 failed and
fell back) and 482 of 488 in development; Jev chose replan in 780 of 780 held-out and 487 of 488 development
consultations. Jev at D1 therefore behaves as the constant rule "always replan", and the H5 saving is the saving from
not consulting a model at D1 at all. H5 is supported as frozen, but it shows that D1 delegation is harmless and cheap,
not that Jev routes well; a rule at D1 would save the same LLM tokens without the 11.8k Jev tokens.

### 10.6 Kalman temperature filter and uncertainty margin (researcher instruction 2026-12-07)

*Why.* Under sensor noise the one-step planner aims at the comfort-band edge from a noisy temperature, so the real
temperature often leaves the band; on held-out seeds `full` recovered only 0.75 (seeds 2024/2025) under high noise.
The researcher asked for noise reduction and abnormality removal in the data path, without rerunning everything.

*What.* An opt-in controller-side state estimator, `run_home(observation_filter=...)`
(`src/hems_sim/simulation/observation_filter.py`), default off, so every earlier result is unchanged:
* a Kalman filter on indoor temperature with a slowly drifting Twin-bias state; the prediction step uses the Twin's
  predicted change for the dispatched action;
* the sensor variance is estimated online from the disagreement of the two independent temperature readings the
  controller receives (observation and settled-temperature meter), so with exact sensors the filter passes readings
  through and with noisy ones it smooths, without being told the condition;
* an uncertainty margin: the planner aims inside the comfort band by min(2 × posterior std, 0.3 °C) on each side (a
  chance-constraint margin that vanishes when the estimate is exact);
* only the controller's planning temperature and planning band change; fault diagnosis keeps the raw readings, and
  scoring and verification use the true meters. An innovation gate (outlier removal) was implemented and rejected on
  development data (it discarded correct readings and lowered recovery). No autoencoder or learned denoiser was used:
  they need clean training pairs, would remove the sensor-fault evidence the diagnosis must see, and do not address
  Twin bias.

*Development (1,306 reference-house episodes, `tune_observation_filter.py`, `observation_filter_dev.json`).* Nine
settings were tried and two wiring faults fixed (the Twin's temperature meter was first left unfiltered; warm-up hours,
where the two readings differ by an hour of lag, polluted the noise estimate). The filter alone kept clean data
unchanged and raised realistic recovery (0.831 → 0.930) but lost under pure noise (high
noise 0.905 → 0.810); with the margin, comfort improved in every noisy cohort (realistic
2.94 → 2.34 °C·h). Development effects were driven by a few window-seed pairs.

*Held-out test 1 (frozen `filter_freeze_v1.json`, fresh seeds 2026/2027, 8 test windows, 24 scenarios, 6,144 offline
runs, none failed).* Tested method: the filter alone (selected on development data); filter + margin exploratory.

| Condition | `full` | filter [95% CI of difference] | filter + margin (exploratory) |
|---|---|---|---|
| realistic | 0.934 | 0.934 [+0.000, +0.000] | 0.934 [+0.000, +0.000] |
| clean | 1.000 | 1.000 [+0.000, +0.000] | 1.000 [+0.000, +0.000] |
| noise_low | 0.825 | 0.825 [−0.027, +0.031] | 0.939 [+0.000, +0.265] |
| noise_high | 0.579 | 0.579 [−0.092, +0.080] | 0.708 [+0.034, +0.242] |

The primary hypothesis (filter alone raises realistic recovery) is **not supported** (no change; `full` already
recovers 0.934 on these seeds), and non-inferiority under high noise is not shown. The exploratory
filter + margin arm gained under both noise levels.

*Held-out test 2 (frozen `filter_freeze_v2.json`, fresh seeds 2028/2029, 4,608 offline runs, none failed).* The
filter + margin arm, unchanged, tested as primary under high noise, with non-inferiority (−5 points, Holm) elsewhere:

| Condition | `full` | filter + margin | Recovery difference [95% CI] | Comfort °C·h difference [95% CI] |
|---|---|---|---|---|
| **noise_high (primary)** | 0.465 | 0.772 | +0.307 [+0.056, +0.613] | −1.000 [−1.600, −0.510] |
| realistic | 0.953 | 0.984 | +0.032 [+0.000, +0.104] | −0.462 [−0.671, −0.281] |
| noise_low | 0.907 | 0.902 | −0.005 [−0.028, +0.017] | −0.518 [−0.670, −0.365] |
| clean | 1.000 | 1.000 | +0.000 [+0.000, +0.000] | −0.012 [−0.034, −0.003] |

**Supported:** under high sensor noise the filter + margin recovers 0.772 against 0.465
(+0.307, window-cluster 95% CI [+0.056, +0.613]); it is non-inferior under clean, realistic and low-noise
conditions and lowers comfort violations under all three noisy conditions (verdict: *adopt-ready: gain under high sensor noise, non-inferior elsewhere*).
Disclosures: the v2 arm was chosen after seeing v1 (where it was exploratory); v2 uses new seeds but the same 8 test
windows; the high-noise gain varies by window (one window-seed pair, 4224/2028, loses 10 episodes). The filter +
margin is an opt-in extension of the frozen method, not part of the confirmatory family in Section 0.

### 10.7 P8.11 held-out backbone comparison (frozen `backbone_freeze_v1.json`, amendment 1)

For budget reasons the researcher reduced the study to Claude Sonnet 5.5 and Gemini 3.8 Flash on 16 episodes
(`backbone_amendment1.json`, recorded before further runs): the first cohort episode of each window-seed pair (8 test
windows × seeds 2024/2025), the same workflow, house and condition, compared with gpt-6-luna (the Jev test's LLM-only
arm). On the 12 oracle-recoverable episodes every backbone restores all of them: difference 0.000 (CI 0 to 0)
for both, non-inferior after Holm — **robust to the backbone**. Per episode, Claude used 79k tokens and
412 s of provider time with 4.0 invalid replies (answered by the safe fallback), Gemini
47k tokens and 155 s, gpt-6-luna 35k tokens and 93 s. Limits: the subset is
14 of 16 battery-fault scenarios, every arm is at the ceiling, and 12 pairs give little power; the result shows that
the safety layer absorbs backbone differences (including Claude's invalid replies), not that the backbones are
equivalent in general. Qwen 3.6 (33 of 64 episodes) and DeepSeek v4.1 Flash (7) were interrupted by quota and are
reported descriptively only (no recovery difference on their completed episodes).

### 10.8 Closing P8.2, P8.3, P8.5, P8.14 and P8.15 (researcher decisions 2026-12-08)

*P8.2 — diagnosis on held-out data* (`summarize_heldout_p82_p83.py`, `heldout_p82_p83.json`; computed from the existing
held-out runs, no new simulation; descriptive, the confirmatory family stays H1–H4). Hour-level after onset, reference
house, 8 test windows × seeds 2022/2023; ECE = expected calibration error of the top-hypothesis probability:

*reference house / clean*

| Diagnoser | Coverage | Accuracy when emitted | Correct or withheld | False-alarm rate | ECE |
|---|---|---|---|---|---|
| full (SCM) | 0.79 | 0.78 | 0.65 | 0.00 | 0.22 |
| full_robust | 0.79 | 0.78 | 0.66 | 0.00 | 0.21 |
| Bayesian | 0.79 | 0.55 | 0.51 | 0.00 | 0.33 |
| rule | 0.52 | 0.79 | 0.49 | 0.00 | 0.24 |
| DBN | 0.98 | 0.58 | 0.61 | 0.07 | 0.40 |
| EECL | 1.00 | 0.42 | 0.45 | 0.00 | 0.50 |
| agentic FDD | 0.89 | 0.48 | 0.47 | 0.06 | 0.47 |

*reference house / realistic*

| Diagnoser | Coverage | Accuracy when emitted | Correct or withheld | False-alarm rate | ECE |
|---|---|---|---|---|---|
| full (SCM) | 0.01 | 0.13 | 0.12 | 0.01 | 0.95 |
| full_robust | 0.02 | 0.05 | 0.12 | 0.02 | 0.96 |
| Bayesian | 0.62 | 0.54 | 0.41 | 0.06 | 0.34 |
| rule | 0.00 | 0.00 | 0.12 | 0.00 | 1.00 |
| DBN | 0.00 | — | 0.12 | 0.00 | 0.64 |
| EECL | 0.93 | 0.11 | 0.10 | 0.93 | 0.81 |
| agentic FDD | 0.28 | 0.21 | 0.13 | 0.31 | 0.64 |

The development pattern holds on unseen windows: on clean data the SCM is as accurate as the rule diagnoser when it names a
cause (0.78 vs 0.79) at much higher coverage (0.79 vs 0.52), with no false alarms and the lowest calibration error; under the realistic condition it withholds a cause in almost
every hour of the reference house (coverage 0.01) and so is uncalibrated as a cause classifier, while the Bayesian
diagnoser keeps naming causes (coverage 0.62, accuracy 0.54). Pooled over the four houses the SCM's realistic coverage is
0.48 with accuracy 0.50 (`heldout_p82_p83.json`). The difference is per-house calibration, not chance: the
reference house uses the global SCM residual-scale multiplier 1.0, while each test house's frozen per-house
calibration (`calibrate_house.py`: zero false alarms on clean calibration windows) selected 5.0. With five times wider
residual scales, sensor noise no longer rules out every hypothesis, so the test houses name causes in 59–72% of
realistic hours (accuracy when emitted 0.29–0.70), but, calibrated on clean data only, they also raise false alarms
on healthy episodes (7–56% of hours). Verified recovery stays 0.97–1.00 in every house, so the abstaining and the
naming SCM lead to the same recovery. Recovery does not depend on named causes (H1, Section 0).

*P8.3 — cause structure on held-out data* (same source; oracle-recoverable reactive episodes, verified recovery;
interval = cluster bootstrap over house × window, episodes nested):

*onset cohort, clean (4 houses)*

| Family | Episodes | full | full_robust | diagnosis-free | Bayesian | full − diagnosis-free [95% CI] |
|---|---|---|---|---|---|---|
| equipment, catalogue | 320 | 1.00 | 1.00 | 0.69 | 0.99 | +0.31 [+0.25, +0.37] |
| equipment, off-catalogue severity | 320 | 0.98 | 0.98 | 0.90 | 0.98 | +0.08 [+0.04, +0.13] |
| simultaneous, catalogue | 128 | 1.00 | 1.00 | 0.47 | 0.98 | +0.53 [+0.44, +0.62] |
| cascading, catalogue | 64 | 1.00 | 1.00 | 0.00 | 0.97 | +1.00 [+1.00, +1.00] |
| intermittent, catalogue | 64 | 1.00 | 1.00 | 1.00 | 1.00 | +0.00 [+0.00, +0.00] |

*onset cohort, realistic (4 houses)*

| Family | Episodes | full | full_robust | diagnosis-free | Bayesian | full − diagnosis-free [95% CI] |
|---|---|---|---|---|---|---|
| equipment, catalogue | 216 | 0.97 | 0.99 | 0.80 | 0.94 | +0.18 [+0.10, +0.25] |
| equipment, off-catalogue severity | 221 | 0.99 | 1.00 | 0.87 | 0.97 | +0.12 [+0.06, +0.19] |
| simultaneous, catalogue | 85 | 0.95 | 0.99 | 0.62 | 0.92 | +0.33 [+0.20, +0.45] |
| cascading, catalogue | 41 | 0.95 | 0.98 | 0.22 | 0.85 | +0.73 [+0.57, +0.88] |
| intermittent, catalogue | 40 | 1.00 | 1.00 | 1.00 | 0.97 | +0.00 [+0.00, +0.00] |

The advantage of the causal workflow over diagnosis-free replanning grows with cause complexity on unseen windows, as
in development: about +0.3 for single catalogue faults (clean), +0.5 for simultaneous and +1.0 for cascading faults on
clean data (+0.33 and +0.73 under the realistic condition); intermittent faults and forecast errors are recovered by
every method shown (the adaptive-model baseline loses some forecast-error episodes under the realistic condition). Descriptive, not a new hypothesis test.

*P8.14 and the unnecessary-intervention part of P8.5 — replay frozen and replicated on held-out windows.* The finite-
candidate replay and omission-based avoidability settings were frozen as used in development
(`configs/simulation/replay_freeze_v1.json`: horizon 3 h, continuation = the method's recorded actions, omission =
repeat the previous action, lexicographic loss EV shortfall → comfort → cost, rejected branches reported as
unassessable) and run once on the 8 test windows (`replay_counterfactual.py --split test`, same 8 scenarios, seed 2022):

| | Development | Held-out |
|---|---|---|
| Episodes / decision hours | 64 / 856 | 64 / 855 |
| Assessable | 100% | 100% |
| Zero lexicographic regret | 91.6% | 90.2% |
| Regret on comfort / on cost | 57 / 15 hours | 47 / 37 hours |
| Avoidable command changes | 17.7% | 17.5% |

The held-out replication matches development; the weakest scenario is again the 65%-capacity heating fault (65% zero
regret, 28% avoidable, `counterfactual_replay_test.json`). Regret is relative to the offered candidates, not global
optimality, and no hypothesis was attached.

*P8.15 — cohort-separated reporting.* Reactive recovery (oracle-recoverable), infeasible, healthy-control, unknown-cause,
preference-change and controller-independent delivery-failure episodes are labelled separately (`add_cohorts`) and
reported separately throughout, with every assigned controller failure kept in its denominator. Two streams are
**out of scope by researcher decision (2026-12-08)**: (1) the *end-to-end language interface* — every experiment starts
from a confirmed structured contract; translating English/Persian requests into contracts exists as a platform feature
(`src/hems_sim/platform/preferences.py`) but is not evaluated, so no claim is made about request understanding; (2)
*prevention* — the thesis evaluates reactive recovery after a fault; acting before a predictable fault causes a
violation is future work.

## 11. Reproduce

The held-out runners check their freeze's file hashes. The Jev, backbone, comfort-handler and filter-v1 freezes are
*closed*: their studies are complete and committed, and the merge of the D2 fix and the Kalman filter (2026-12-07)
changed files they lock, so their runners now refuse to start. Reproduce a closed study by checking out the
`code_commit` recorded in its freeze; the protocol freeze and filter v2 still validate on the current code (register in
`agent/agent.md`). The notebook is rebuilt with `scripts/notebook/` (see its README).

Raw outputs. The per-episode run files (about 725k files, 19 GB) stay in the git-ignored `outputs/` folder on the
researcher machine and are not uploaded anywhere. `reports/setup/outputs_manifest.json` (written by
`scripts/setup/build_outputs_manifest.py`) lists, per folder, the file count, size and date, the committed results it
feeds, the command that regenerates it and the governing freeze. The committed tables in `reports/experiments/` are the
inputs of every number in this report and the notebook, so neither needs `outputs/`. Simulated runs are deterministic
given the freeze commit and seeds; live (LLM) runs cost API credit and are not bit-reproducible. `outputs/home_dispatch/`
(11 GB) is runtime scratch and feeds no result.

```
.venv\Scripts\python.exe scripts\simulation\run_campaign.py --plan v2 --campaign campaign_v3 --studies main,robustness,sensor_aware,onset,tariff,hs1,h4,adaptive,ablation,realistic,paper_baselines,handover_v3,houses --workers 14
.venv\Scripts\python.exe scripts\simulation\summarize_campaign.py outputs\campaign\campaign_v3 reports\experiments\campaign_v3
.venv\Scripts\python.exe scripts\simulation\replay_counterfactual.py --horizon 3
.venv\Scripts\python.exe scripts\simulation\summarize_live_h1.py outputs\live_h1\gpt-6-luna\d1-explicit-routes-v2\handover_cohort_v3\hierarchical --model gpt-6-luna
```
Held-out (requires the committed protocol freeze):
```
.venv\Scripts\python.exe scripts\simulation\build_handover_cohort_v3.py --split test
.venv\Scripts\python.exe scripts\simulation\run_campaign.py --plan heldout --campaign heldout_v1 --workers 14
.venv\Scripts\python.exe scripts\simulation\rerun_heldout_failed.py heldout_v1 --workers 14
.venv\Scripts\python.exe scripts\simulation\summarize_campaign.py outputs\campaign\heldout_v1 reports\experiments\heldout_v1
.venv\Scripts\python.exe scripts\simulation\analyze_heldout.py reports\experiments\heldout_v1_runs.csv.gz reports\experiments\heldout_v1_confirmatory --split test
```
Follow-up studies (Section 10; the live steps call the GapGPT API):
```
.venv\Scripts\python.exe scripts\simulation\run_ablation_v2.py --workers 14
.venv\Scripts\python.exe scripts\simulation\run_ablation_v2.py --summarize
.venv\Scripts\python.exe scripts\simulation\tolerance_sensitivity.py
.venv\Scripts\python.exe scripts\simulation\run_live_p87.py --confirm-live --model gpt-6-luna --episodes 40
.venv\Scripts\python.exe scripts\simulation\summarize_live_p87.py --model gpt-6-luna
.venv\Scripts\python.exe scripts\simulation\run_live_h1.py --confirm-live --model gpt-6-luna --episodes 40 --topology centralized
.venv\Scripts\python.exe scripts\simulation\run_live_h1.py --confirm-live --model gpt-6-luna --episodes 40 --topology decentralized
.venv\Scripts\python.exe scripts\simulation\collect_jev_traces.py --confirm-live
.venv\Scripts\python.exe scripts\simulation\label_jev_traces.py --workers 6
.venv\Scripts\python.exe scripts\simulation\calibrate_jev_gates_v2.py reports\experiments\jev_traces_labeled.json configs\simulation\jev_gates_v1.json --model typesafe/jev-1.14 --max-error 0.10 --min-accepted 30
.venv\Scripts\python.exe scripts\simulation\run_live_jev.py --confirm-live --jev-point D5
.venv\Scripts\python.exe scripts\simulation\run_live_jev.py --confirm-live --jev-point D1
.venv\Scripts\python.exe scripts\simulation\summarize_live_jev.py
.venv\Scripts\python.exe scripts\simulation\run_jev_heldout.py --stage prepare
.venv\Scripts\python.exe scripts\simulation\run_jev_heldout.py --stage live --confirm-live
.venv\Scripts\python.exe scripts\simulation\analyze_jev_heldout.py
.venv\Scripts\python.exe scripts\simulation\tune_observation_filter.py --config kfa2_nogate --config kfa2_m2 --workers 11
set WORKERS=11 && .venv\Scripts\python.exe scripts\simulation\run_filter_heldout.py
.venv\Scripts\python.exe scripts\simulation\analyze_filter_heldout.py
set WORKERS=11 && .venv\Scripts\python.exe scripts\simulation\run_filter_heldout_v2.py
.venv\Scripts\python.exe scripts\simulation\analyze_filter_heldout_v2.py
.venv\Scripts\python.exe scripts\simulation\run_backbone_subset.py --confirm-live
.venv\Scripts\python.exe scripts\simulation\analyze_backbone_subset.py
.venv\Scripts\python.exe scripts\simulation\summarize_heldout_p82_p83.py
.venv\Scripts\python.exe scripts\simulation\replay_counterfactual.py --split test --horizon 3 --workers 8
.venv\Scripts\python.exe scripts\simulation\tune_comfort_handler.py --config k1_nobias_cap02 --workers 12
.venv\Scripts\python.exe scripts\simulation\summarize_comfort_handler.py
set WORKERS=12 && .venv\Scripts\python.exe scripts\simulation\run_handler_heldout.py
.venv\Scripts\python.exe scripts\simulation\analyze_handler_heldout.py
.venv\Scripts\python.exe scripts\simulation\tune_d2_policy.py --workers 8
```
The notebook needs matplotlib (not in `.venv`); it was executed with the system Python 3.14 and reads only the
committed tables in `reports/experiments/`.
