# P8.1 / P8.13 — Protocol and analysis-plan freeze

Status: **approved and frozen, 2026-12-05** (researcher instruction "Freeze and run held-out").
The frozen protocol is `configs/simulation/protocol_freeze_v1.json`: it records the SHA-256 of
this document, the configurations, the cohort rules and the confirmatory analysis script
(`scripts/simulation/analyze_heldout.py`). The runtime unlocks the held-out test windows and test
houses only while every recorded digest still matches (`hems_sim.experiments.protocol_freeze`).
Sections 1–6 keep their development history; where they say *proposed*, the frozen value is the
one stated in section 8.

## 1. Study identity

| Item | Proposed frozen value | Source |
| --- | --- | --- |
| Simulator | CityLearn 3.2.0 @ `fd86484b`, building `resstock-amy2018-2021-release-1-102040` | P1 |
| Split | `stratified_split_v2` (approved 2026-11-30): 8 fit, 8 calibration, 8 development, 8 test windows, 2 per season | approved |
| Held-out set | the 8 test windows; never executed before approval of this document | approved |
| Episode | 32 transitions; LSTM warm-up local 0–13; scored local 14–31 (18 h) | runtime |
| Seeds | 2022, 2023 (nested within windows; EV contract and sensor noise draws depend on them) | split |
| EV contracts | `ev_profile='varied'` (target 0.7/0.8/0.9, deadline local 29–31, seeded per window/seed) | campaign v2 |
| Tariff | declared TOU (`declared_tariff_v1.json`), with look-ahead enabled for all optimizing methods | config v3 |
| Workflow | `causal_intervention_v3.json` (calibration-selected) | receipt |
| Baselines | rule-based HEMS v1 (tuning showed no better gains), Bayesian baseline `home_bayes_baseline_v1.json`, rule diagnosis | receipts |
| Probe policy | approved 2026-11-27 (1 device, 1 h, ≤3/episode, normalized limits) | approved |

## 2. Cohorts (labelled before method outcomes)

Recoverability is labelled by the evaluator-only oracle witness (true fault, same
planner and gate) on each (window, seed, scenario, condition) before any compared
method's outcome is inspected.

* reactive, recoverable — primary denominator N
* reactive, infeasible — conflict-handling suite
* healthy — false alarms / unnecessary interventions
* preference change — negotiation suite (no original-contract recovery claimed)
* unknown cause — withheld mechanisms (PV output, battery capacity)
* delivery failure — controller-independent; accounting checks only

**Common already-violating handover (implemented 2026-12-01, construction pending approval).**
`scripts/simulation/build_handover_cohort.py` runs a shared pre-handover controller (the nominal
diagnosis-free planner, i.e. a HEMS unaware of the fault) on each development (window, seed, fault).
The handover is the first opening at or after onset whose true indoor temperature is outside the
comfort band while a full verification window still fits. Every method then dispatches the shared
controller's recorded commands up to the handover and controls from it; the runtime certifies the
identical plant state by digest (`run_home(handover=...)`). Scoring time zero is the handover hour.
The oracle witness labels recoverability from the handover state. Result
(`configs/simulation/handover_cohort_candidate_v1.json`): 94 of 224 development fault episodes reach a
violating handover (median 4 h after onset); the other 130 are prevention-type episodes.

Known limitation: the trigger is a comfort violation, so EV-only and battery faults rarely enter
(2/16 each); their violation is a missed EV deadline at the end of the episode, which leaves no
verification window. An EV-progress trigger (projected deadline infeasibility) would be needed to
include them.

## 3. Endpoint parameters (METRICS_PROTOCOL v1.0)

| Parameter | Proposed | Note |
| --- | --- | --- |
| Verification window W | 3 h | `HomeContract.verification_steps` |
| Restoration cutoff c | scored hour 15 (= H − W) | latest start that still allows a full window |
| Observation horizon H | 18 scored hours | episode length |
| Analysis cap H* | 18 h | failure-penalized capped time |
| EV tolerance ε_E | 0.01 kWh | |
| Comfort status tolerance ε_T | 0.0 °C (raw degree-hours always reported) | |
| Replay horizon (P8.14) | 3 h | development value |

## 4. Hypotheses and statistics

* **H1 (primary):** full − diagnosis-free verified recovery, percentage points.
* **Secondary family (Holm, familywise α = 0.05):** H2a full vs rule diagnosis,
  H2b full vs Bayesian diagnosis, H3 full vs no Twin ranking, H4 active vs
  passive on the probe-eligible cohort.
* **Supplementary:** H-S1 single-action vs conditional multi-step plans (implemented as
  `full_lookahead` vs `full_conditional`; plan parameters pending approval), H5 Jev (P7.9), backbones, topologies, robustness.
* **Estimator:** paired cluster bootstrap over physical windows, all methods and
  nested seeds resampled together, 10,000 resamples (*proposed*), percentile 95%
  intervals; one-sided p-values from the bootstrap distribution for Holm.
* **Pooling:** equal weight per recoverable episode; stratified results by
  season, family and severity reported alongside.
* **Sample size:** *to be filled from campaign v2 variance* (section 6).

## 5. Rerun and failure policy

Method failures, timeouts and fallbacks stay in the denominator. Only
infrastructure-invalid runs (simulator crash before the first controlled hour,
host loss) may be rerun, under one rule applied to all methods. Every rerun is
logged. Model/API version drift is recorded as a reproducibility limitation.

## 6. Pilot precision and sample size

*Filled in from campaign v2 (development windows, clean condition, 220 recoverable fault episodes per
method). These are information for the researcher's decision, not a chosen target.*

Unit: the physical window. Between-window SD of the per-window mean paired difference (method − full);
half-width of a two-sided 95% t-interval for n windows; windows needed for 80% power at α = 0.05
(two-sided, one-sample t on window means) if the true effect equals the development estimate. No Holm
adjustment is applied here; with Holm over the family of section 4 the required counts grow.

| Contrast | Metric | Mean diff | Between-window SD | ±95% n=8 | n=16 | n=24 | Windows for 80% power |
|---|---|---|---|---|---|---|---|
| H1 diagnosis-free | verified recovery | −0.177 | 0.051 | 0.042 | 0.027 | 0.021 | 3 |
| H1 diagnosis-free | comfort °C·h | +2.53 | 0.75 | 0.62 | 0.40 | 0.32 | 3 |
| H3 no Twin ranking | comfort °C·h | +0.056 | 0.071 | 0.059 | 0.038 | 0.030 | 15 |
| H2a rule diagnosis | verified recovery | −0.033 | 0.037 | 0.031 | 0.020 | 0.016 | 13 |
| H2a rule diagnosis | comfort °C·h | +0.69 | 0.24 | 0.20 | 0.13 | 0.10 | 4 |
| H2b Bayesian | comfort °C·h | −0.22 | 0.33 | 0.28 | 0.18 | 0.14 | 20 |
| robust when uncertain | comfort °C·h | −0.06 | 0.16 | 0.13 | 0.08 | 0.07 | 56 |

Implications:

* The locked test split has 8 windows. That is enough for H1 and for the H2a comfort contrast, but not for
  H3, the H2a recovery contrast or H2b at the development effect sizes.
* Recovery contrasts among diagnosis-aware variants are at a ceiling (zero variance) in clean conditions;
  they can only be powered in the robustness conditions, where the variance is much larger.
* Options for the researcher: (a) keep 8 test windows and pre-register H3/H2b as estimation-only;
  (b) enlarge the held-out set before freezing (requires a new split approval; the fit, calibration and
  development sets must not be reused); (c) designate co-primary endpoints only for H1.

## 7. Approval

| Item | Status |
| --- | --- |
| Cohort construction (section 2) | **approved 2026-12-05**: handover_cohort_v3 (decision 2026-12-04) primary, onset co-primary |
| Endpoint parameters (section 3) | **approved 2026-12-05** as tabled (W = 3 h, cutoff H − W, H = 18 h, ε_E = 0.01 kWh) |
| Statistical plan (section 4) | **approved 2026-12-05** as frozen in section 8 (10,000 resamples) |
| Sample size (section 6) | **approved 2026-12-01: option (a)** — 8 test windows; H1 confirmatory; H2a/H2b, H3, H4, H-S1 and robustness contrasts estimation-only with window-cluster CIs |
| Test-window execution | **unlocked 2026-12-05** by `protocol_freeze_v1.json` (committed before any test-window run) |

### Researcher decisions, 2026-12-01

* **Sample size:** option (a), as recorded in section 7.
* **Uncertainty handling:** `full` stays as calibrated (`causal_intervention_v3`). Worst-case ranking
  when uncertain (`full_robust`) and the sensor-aware SCM disposition are reported as robustness
  variants, not defaults.
* **H4 / probe policy:** the approved 2026-11-27 magnitudes are too small to be informative. A larger,
  still bounded simulation-only probe policy is to be proposed (selected on calibration windows) and
  approved before H4 is rerun.
* **H-S1:** recorded as a negative supplementary result with `conditional_plan_candidate_v1` as reported.
* **D5 payload v2** (objective, noise-free scores, merged duplicate commands) approved after the live pilot.

### Multi-building design (researcher decisions, 2026-12-02)

* **Houses:** 12 additional CityLearn 3.2.0 ResStock houses, 4 per climate: mild (Alameda, CA),
  cooling-dominated (Travis, TX) and heating-dominated (Chittenden, VT). They were drawn with
  `default_rng(2022)` from the houses that pass a pre-stated screen: LSTM median monthly RMSE
  ≤ 0.8 °C and the frozen heat pump meeting ≥ 90% of hourly heating and of cooling demand.
  197 of 247 houses are eligible (`select_buildings.py`, `configs/simulation/building_set_v1.json`).
* **Roles:** in each climate, 3 development houses and 1 **held-out test house never used in
  development**. The runtime refuses any run on a test house until the protocol freeze. The
  reference Alameda house stays a development house.
* **Packages:** `build_building_package.py` freezes the annual autosizing and adds the same synthetic
  EV schedule and declared TOU tariff as the reference house. It reproduces the recovered reference
  package value-for-value. A house's hot-water tank stays passive (HEMS scope: HVAC, battery, EV).
* **Calibration:** every house-specific parameter is re-fitted per house on that house's own fit and
  calibration windows, with the reference-house rules (`calibrate_house.py`): the Bayesian baseline,
  the SCM disposition (stage-C replay) and the rule-based gains. Workflow design choices stay global.
* **Inference:** the house is the unit for cross-building claims (two-stage bootstrap: houses, then
  windows within a house); climate is reported as a factor.
* **Twin correction found while generalizing:** batteries with depth of discharge < 1 start below their
  floor. The Twin now lets them idle or charge (not discharge) from below the floor. The reference
  house (DoD = 1) is unaffected; its results are bit-identical.

### Researcher decisions, 2026-12-03

* **Primary cohort:** the common already-violating handover cohort is approved as the primary
  reactive cohort, with a second trigger so EV and battery faults can enter. The EV trigger fires at
  the first post-onset hour when the EV's measured energy is observably below what the shared
  controller's own plan predicted, in an episode whose shared run then misses the EV deadline. The
  comfort trigger is unchanged. Recoverability is labelled by the oracle witness from the handover
  state. The onset cohort is reported as secondary.
* **H5 non-inferiority margin:** δ_R = 5 percentage points of verified recovery. A Jev mode passes if
  R_Jev − R_LLM > −5 points (lower 95% bound) and its inference cost per assigned episode is lower.
* **Additional baseline:** an adaptive-model controller (online re-estimation of Twin device parameters
  from observed responses, with no causal model and no abstention), compared with the full workflow on
  the same episodes.
* **H4 cohort:** H4 is evaluated on a predeclared probe-eligible cohort. Eligibility is defined from the
  passive run only: at least one post-onset hour in which passive diagnosis abstains or is confounded.
* **Additional metrics:** time to supported diagnosis; safety-gate interventions per method and model;
  inference cost per episode (calls, tokens, latency); diagnosis reliability curves with expected
  calibration error.
* **Live-model validation:** H1 replicated with a live backbone in both arms on the handover cohort;
  run-to-run repeatability of live choices (3 repeats of the pilot episodes per model).
* **D1 routing prompt (workflow prompt `d1-explicit-routes-v2`):** before the cross-model comparison,
  D1 offered a single route (`replan`). A live recheck (Claude Sonnet 5.5, 2026-12-03) abstained at D1 in
  26 hours, always with only `replan` offered, which silently sent those hours to the deterministic
  fallback. Approved fix: D1 offers two explicit routes, each described in the payload
  (`choice_descriptions`): `replan` (diagnosis-aware replanning, then D5) and `keep_current_schedule`
  (dispatch the validated deterministic fallback). A null reply now means only "unsure". Consequences:
  scripted arms always choose `replan`, so scripted results are unchanged; live receipts record
  `workflow_prompt_version`, live runs under the earlier prompt are reported separately and never
  pooled, and live H1 outputs are stored per prompt version. Model-chosen `keep_current_schedule`,
  abstentions and provider or reply failures are reported as consultation outcomes, not counted as
  safety-gate interventions.

### Researcher decisions, 2026-12-04 (audit fixes, Parts 0–2)

* **Primary cohort replaced (supersedes 2026-12-03):** the v2 handover was triggered by the
  diagnosis-free planner's own failure and that planner was also the H1 comparator, so H1 was
  selected on the comparator's failure (0/21 EV-trigger recoveries by construction). The primary
  cohort is now `handover_cohort_v3`: every development fault episode hands over at a fixed hour,
  onset + 3 h, after a prefix run by the evaluator-only `shared_fallback` controller (the shared
  deterministic fallback; not a compared method). No episode is selected on an outcome; whether the
  state already violates comfort at handover is recorded for a secondary subgroup. The onset cohort is
  co-primary. Recoverability is labelled by the oracle witness from the handover state.
* **Confirmatory condition:** `realistic` = low sensor noise + device Twin mismatch + a plant–Twin
  thermal mismatch whose size is selected on FIT windows (`calibrate_thermal_mismatch.py`, target
  one-hour Twin RMSE 0.3 °C). Clean results remain development references.
* **H2c (confirmatory secondary, in the Holm family):** R_F − R_A > 0, where A is the adaptive-model
  baseline. The secondary family is now H2a, H2b, H2c, H3, H4.
* **D2 and topologies:** D1 may route to `diagnose`, which consults D2 (`query_belief` or `abstain`);
  replanning continues only on a supported diagnosis. Off by default; scripted results without it are
  unchanged. Topologies are run live in the home loop.
* **Fixes affecting every study:** common random numbers for sensor noise; gate outcomes recorded per
  category (rejected selection, blocked physical, blocked service, flagged service, planner infeasible,
  model fallback, scenario); one rule-based HEMS definition (v1 rules) on every house; the adaptive
  model learns every hour; one EV tolerance (0.01 kWh) in runtime, executor and scorer; run records
  carry the code version and a campaign folder cannot be resumed by different code.
* **New scenarios:** `temperature_sensor_bias` (indoor sensor +0.7 °C from onset; outside every
  catalogue, so correct diagnosis is withheld/unknown), `intermittent_ev_power` (charger at 50% in
  alternate hours), `sequential_heating_then_ev` (heating 50% at onset, EV charger 50% from onset + 4 h).
* **New ablations:** no abstention/unknown, no confounded status (each on `full_robust` and `full`+D2),
  open-loop (unsynchronized) Twin, model payload without the diagnosis (live only), blocking gate (on
  `full`, diagnosis-free and rule-based HEMS).

## 8. Frozen confirmatory plan (2026-12-05)

* **Held-out data:** the 8 test windows of `stratified_split_v2`, seeds 2022 and 2023, on the
  reference house and the three held-out test houses of `building_set_v1` (one per climate). Test
  houses are calibrated by the frozen per-house rules (`calibrate_house.py`) on their own fit and
  calibration windows only.
* **Design:** the development design unchanged (same code path, methods and options):
  `handover_v3` (held-out cohort built by `build_handover_cohort_v3.py --split test`, clean and
  realistic), the onset cohort in the realistic condition (`realistic`) and in the clean condition
  (`main`); 15 methods (the 14 development methods plus the adaptive model). Campaign
  `outputs/campaign/heldout_v1`, `run_campaign.py --plan heldout`.
* **Primary (H1):** full − diagnosis-free verified recovery on the reactive, recoverable episodes
  of the realistic handover cohort, reference house; paired window-cluster bootstrap (seeds nested),
  10,000 resamples, seed 20261205; supported if the one-sided bootstrap p < 0.05.
* **Secondary family (Holm, familywise α = 0.05):** H2a (rule diagnosis), H2b (Bayesian), H2c
  (adaptive model), H3 (no Twin ranking), H4 (active − passive on the probe-eligible cohort), same
  cohort and estimator. Per option (a), H2b, H3 and H4 are expected to be underpowered and are read
  mainly as estimates.
* **Onset co-primary:** the H1 contrast on the realistic onset cohort, reference house, reported beside
  the handover result and never pooled with it.
* **Estimation only:** H1 across the four houses (two-stage bootstrap), per house, in the clean condition;
  comfort degree-hours, cost and EV deadline for full vs diagnosis-free on all fault episodes.
* **Failures:** method failures stay in the denominator (recovery 0); only infrastructure-invalid runs
  may be rerun, under one rule for all methods, and every rerun is logged.
* **Dry run:** the analysis script was run on development data before the freeze and reproduces the
  development preview (H1 +0.228, CI 0.114 to 0.304; ten houses +0.140).
