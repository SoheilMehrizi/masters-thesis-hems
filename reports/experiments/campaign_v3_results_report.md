# Development campaign v3 — results report

*Recorded 2026-12-05. Development evidence only: the three test houses and held-out windows were never run, the
P8 protocol is not frozen, and no P8 task is marked complete. The campaign uses the scripted LLM stand-in;
live models appear only in Section 7.*

Full analysis, tables and figures: [notebooks/HEMS_Final_Results.ipynb](../../notebooks/HEMS_Final_Results.ipynb)
(executed, 0 errors). Figures: [figures/](figures/).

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

* Development windows only; held-out locked; P8 protocol not frozen.
* Scripted LLM stand-in for the campaign; the live replication uses one backbone on 40 episodes.
* Reference-house contrasts rest on 5–8 physical windows; several CIs touch zero.
* Simulation only (CityLearn 3.2.0, synthetic faults); plant–Twin mismatch is a calibrated thermal bias.
* Adapted literature baselines are not the original papers' numbers; LA-UPAHEM runs carry the post-audit code
  version (c920cdf), the rest of the campaign b092e2b (the change touches only that controller's path).
* No oracle labels for paper-baseline runs on the 9 non-reference houses under the realistic condition (the
  houses study is clean only); those realistic recovery contrasts use the reference house alone. The tariff study
  is compared on cost only.

## 9. Task status (nothing ticked complete)

| Task | Status after v3 |
|---|---|
| P7.9, P7.19, P7.20 | Open (not addressed by this campaign) |
| P8.1, P8.13 | Open — freeze needs researcher approval |
| P8.2, P8.3, P8.5, P8.8, P8.9, P8.10, P8.14, P8.15 | Development evidence in this report; final evaluation pending freeze + held-out |
| P8.4 | Development evidence (null result) |
| P8.6 | Open — topologies not compared in v3 |
| P8.7 | Open — direct LLM scheduling vs LLM-orchestrated optimisation not run (smoke receipts only); the live studies in Section 7 are workflow/backbone evidence (P8.11) |
| P8.11 | Partial — repeatability for 6 backbones and live H1 with gpt-6-luna; Jev variants need frozen Jev gates (P7.9); held-out backbone comparison not run |
| P8.12 | Implemented; used for every run |
| P9.x | Open; this report and the notebook feed P9.5/P9.6 |

## 10. Reproduce

```
.venv\Scripts\python.exe scripts\simulation\run_campaign.py --plan v2 --campaign campaign_v3 --studies main,robustness,sensor_aware,onset,tariff,hs1,h4,adaptive,ablation,realistic,paper_baselines,handover_v3,houses --workers 14
.venv\Scripts\python.exe scripts\simulation\summarize_campaign.py outputs\campaign\campaign_v3 reports\experiments\campaign_v3
.venv\Scripts\python.exe scripts\simulation\replay_counterfactual.py --horizon 3
.venv\Scripts\python.exe scripts\simulation\summarize_live_h1.py outputs\live_h1\gpt-6-luna\d1-explicit-routes-v2\handover_cohort_v3\hierarchical --model gpt-6-luna
```
The notebook needs matplotlib (not in `.venv`); it was executed with the system Python 3.14 and reads only the
committed tables in `reports/experiments/`.
