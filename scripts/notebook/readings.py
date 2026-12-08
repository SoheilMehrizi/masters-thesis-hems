"""Written analysis cells for notebooks/HEMS_Final_Results.ipynb (dict R, read by build_final_results.py)."""
import json

R = {}

# ------------------------------------------------------------------ Part I
R['split'] = """**Analysis — data split.** The figure shows the four roles across the 2018 weather year. Each role has two windows per meteorological
season, so every role sees winter heating, summer cooling and the shoulder seasons. The cell then checks two guarantees:
the split's `test_access_enabled` flag is still `False`, and **none of the eight test windows appears anywhere in the
170,176 campaign runs**. Every result below therefore comes from the eight development windows
(984, 1104, 1656, 1776, 4344, 4512, 6312, 6432), over 10 development houses in three climates.

*Implication.* The development set was used both to build the analysis and to read its results. The estimates are
therefore *optimistic by construction*. They show direction and plausible size. The unbiased confirmatory test on the
held-out windows, run after the protocol freeze, is reported in Part VII."""

R['design'] = """**Analysis — architecture.** The diagram is the experimental logic of the whole thesis. The full workflow is a chain:
noisy measurements → SCM diagnosis with abstention → candidate actions → Twin ranking over the diagnostic belief → LLM
decision (D1 route, D2 optional diagnosis check, D5 candidate choice) → independent safety gate → plant. The loop closes every hour.
Each purple label marks the link that a comparator or an ablation replaces, and the rest of the chain stays fixed.
This one-change-at-a-time design is what lets the paired contrasts in Parts II–IV be read causally. For example, *diagnosis-free*
differs from *full* only in the diagnosis link, so any difference between them is attributable to diagnosis (H1).
The independent gate sits *after* the LLM, so no method, including the live models in Part V, can dispatch a command
the gate has not checked."""

R['tests'] = """**Analysis — contract tests.** The full suite passes in the current code state: 144 tests (137 simulation,
4 tooling, 3 UI) in 25 modules, with 2 slow simulator tests skipped by default. These tests are preconditions, not results. They establish:
* agents cannot see future rows or latent simulator state;
* authority is checked after the LLM's selection;
* the runtime refuses held-out or invalid assignments;
* the P8.12 scorer reproduces its hand-computed fixtures;
* the handover cohort certifies an identical plant state by digest before every method takes over.

If any of these failed, the comparisons below would not be valid. Because they pass, a difference between two arms can come
only from the component that differs between them."""

R['twin'] = """**Analysis — Twin parity.** On nominal windows from FIT, CALIBRATION and DEVELOPMENT, the Twin's one-step replay
matches the plant to within 3×10⁻⁶ °C in indoor temperature and 4×10⁻⁷ kWh on the AC bus. This is numerical
round-off. The Twin is therefore an exact copy of the plant dynamics *when nothing is wrong*. Every Twin–plant difference in the experiments
comes from deliberate sources: the injected fault, the calibrated thermal mismatch (I.6) or the device-Twin mismatch
condition. It never comes from an implementation error.

*Caveat.* Parity on nominal windows is not physical validity for a real building. It only shows that the Twin used for
ranking is internally consistent with the simulated plant."""

R['mismatch'] = """**Analysis — calibrated mismatch and reference diagnosers.** The left panel shows the realistic condition's plant–Twin
thermal bias, selected on FIT windows. A bias of 0.01 gives a one-hour Twin RMSE of 0.38 °C, close to the 0.3 °C target
and comparable to the error of a well-identified grey-box building model. The Twin is therefore imperfect in a realistic,
not adversarial, way. The right panel and the table show the reference-paper diagnosers (DBN, EECL) refitted per house:
* the DBN chooses the same threshold and CPT form in every house;
* EECL's learned parents differ between houses. For example, cooling-capacity faults are explained by EV grid energy in some houses
  and by indoor temperature and cooling energy in others.

These baselines learn house-specific, partly spurious, associations. That foreshadows their weaker accuracy and calibration in II.7."""

R['components'] = """**Analysis — handover cohort v3 and LA-UPAHEM actors.** The primary cohort has 5,440 entries (2,720 per condition,
10 houses, 17 fault scenarios). At the 3-hour handover, **21% of clean but 76% of realistic episodes already violate the
service contract**. Under realistic sensing the fallback prefix controller loses control far more often, so the primary
endpoint is mainly a test of *recovering from an existing violation*, not of preventing one. The per-scenario table shows
where this happens. Heating faults are violating in 88–89% of realistic episodes. Battery, EV and PV faults are violating
at 72%, entirely through the realistic sensing and thermal mismatch, since they are never violating when clean.

The LA-UPAHEM actors were trained with the paper's full budget (5 rounds × 5 candidates × 90 episodes). They still produce
64–191 °C·h of comfort violation on calibration windows. This is the first sign that the adapted method trades comfort
for cost, which IV.3 confirms."""

R['matrix'] = """**Analysis — study matrix.** The heat map shows how the 170,176 runs are distributed.
* **Primary study:** `handover_v3` (81,600 runs; 15 methods × 17 scenarios × 8 windows × 2 seeds × 2 conditions ×
  10 houses).
* **Generalisation:** the nine-house replication `houses` (48,384 runs).
* **Targeted studies (≤ 15,000 runs each):** ablations, robustness, sensor-aware calibration, H4, H-S1, fault timing,
  tariff, adaptive model, paper baselines.

Every comparison is paired: the same (house, window, seed, scenario, condition) is run once per method. This is why the
analysis uses paired differences and a window-cluster bootstrap rather than unpaired group means. The oracle witness appears in
every study only to label recoverability and is never compared."""

R['completion'] = """**Analysis — completion and safety.** All 170,176 assigned runs completed: no crash, no controller exception, no
missing run. No method produced a physical or an authority violation interval in any study (158,624 compared runs).
Safety is therefore not where the methods differ; the gate keeps every arm inside its physical and authority envelope. The
**fallback column** shows where the methods do differ. The rule-based HEMS falls back in 130,819 intervals, about 12.5 per run, and the
adapted literature controllers in 28,000–32,000. The workflow arms fall back about 1–2.3 times per run, mostly
because of the injected delivery-failure scenarios. A controller without a fault model relies on the safety net far more
often. This is the expected price of not modelling faults, and it is a secondary safety finding in its own right."""

# ------------------------------------------------------------------ Part II
R['4_1'] = """**Analysis — verified recovery by method (Figure 04).** The oracle witness labels 92 realistic and 210 clean
reference-house episodes as recoverable. Under the **realistic (confirmatory) condition** the methods separate into three tiers:

| Tier | Methods | Realistic recovery |
|---|---|---|
| Top | full workflow, its variants (active, causal, robust), no Twin ranking, Bayesian diagnosis | 98.9–100% |
| Middle | diagnosis-free, optimizer only, rule diagnosis, DBN, Agentic FDD, adaptive model | 76–83% |
| Bottom | rule-based HEMS | 12% |

The clean condition gives the same picture. The two exceptions are rule diagnosis and DBN, which reach 94% and 100%
when clean. They collapse to the diagnosis-free level only under noise, because they stop emitting diagnoses.

*Interpretation.* Under noise, the methods without a working diagnosis all land on the same value (0.761). They are
behaviourally identical to replanning as if the house were healthy. This is the first sign that, in this design, recovery
depends on whether the planner accounts for the fault *at all*, more than on which diagnoser names it."""

R['primary'] = """**Analysis — primary contrasts (Figure 05).** The confirmatory H1 contrast on the realistic handover cohort:
diagnosis-free replanning recovers **22.8 points less** than the full workflow (95% window-cluster CI −30.4 to −11.4).
In 21 of 92 recoverable episodes diagnosis-free fails where the full workflow recovers, and the reverse never happens. The
comfort and cost panels show the trade-off:
* diagnosis-free accumulates **+4.16 °C·h** more comfort violation per episode (CI 2.76 to 5.61);
* it is **0.51 cheaper** (CI −0.71 to −0.33), because it does less, not because it is more efficient.

Among the other arms, *full + robust when uncertain* buys a further −1.05 °C·h of comfort at +0.39 cost. Bayesian diagnosis is
statistically indistinguishable from the full workflow. EECL is the worst diagnoser-substitution arm (−31.5 points, with high cost).

*Interpretation and caution.* The effect is large and the interval excludes zero. But the inference rests on 5 physical windows
of one house, and under the realistic condition the SCM names a cause in only 2% of hours (II.7). The advantage
therefore does **not** come from correct named diagnoses. It comes from what the workflow does while the SCM withholds a
cause: it plans over the posterior's plausible causes instead of assuming a healthy house. The thesis should present the
contribution as *uncertainty-aware causal planning*, not as diagnostic accuracy."""

R['family'] = """**Analysis — confirmatory family preview (Figure 05b).** This is a dress rehearsal of the planned confirmatory analysis
on development data. H1 is tested alone. H2a–H4 form a Holm-corrected family.

| Hypothesis | Estimate (verified recovery) | Result |
|---|---|---|
| **H1** (full vs diagnosis-free) | +0.228 | p = 0.0008, supported |
| **H2a** (full vs rule diagnosis) | +0.228 | p_Holm = 0.004, supported, because rule diagnosis collapses to diagnosis-free under noise |
| **H2b** (full vs Bayesian diagnosis) | −0.011 (CI −0.029 to 0.000) | not supported; the Bayesian diagnoser is, if anything, slightly better |
| **H2c** (full vs adaptive model) | +0.163 | p_Holm = 0.30, positive but not significant after correction |
| **H3** (Twin ranking) | exactly 0 | no effect on recovery |
| **H4** (active probing) | exactly 0 | no effect on recovery |

*Implication.* If the held-out data behaved like the development data, the confirmatory test would support H1 and H2a and
reject H2b–H4. (Part VII shows what happened: H1 and H2a were confirmed, and H2c was also confirmed.) The thesis should prepare the reader for this mixed outcome. The causal workflow beats the
diagnosis-free and rule-based approaches. It does not beat a well-specified Bayesian diagnoser, and the Twin-ranking
and probing components do not change the recovery endpoint."""

R['subgroup_violating'] = """**Analysis — subgroups by state at handover (Figure 05c).** The H1 advantage is not confined to easy episodes.
* **Realistic, already violating at handover (67 episodes):** full recovers 98.5% vs 74.6% for diagnosis-free (−0.239, CI −0.315 to −0.071).
* **Realistic, not yet violating (25 episodes):** 100% vs 80% (−0.200; the interval is degenerate because the 5 failures fall in so few windows, so read it with care).
* **Clean, already violating (42 episodes):** the full workflow drops to 92.9%, and the adaptive model and Bayesian diagnosis recover 100% (+0.071, CI touching 0).

This is the same pattern as H2b: once the house is already out of contract, a diagnoser that commits early to a cause
recovers slightly more often than the SCM, which waits for evidence."""

R['subgroup'] = """**Analysis — all ten houses, handover cohort.** The two-stage bootstrap resamples houses, then windows within houses.
Across the 10 development houses, the realistic diagnosis-free deficit is **−0.140 (CI −0.196 to −0.083)** over 917
recoverable episode pairs, and the clean deficit is −0.265 (CI −0.291 to −0.235).
* The effect is smaller than on the reference house but clearly non-zero, so H1 generalises beyond one house.
* **Under noise:** the adaptive model (−0.149), rule diagnosis (−0.076) and all three reference-paper diagnosers (−0.12 to −0.18) remain significantly below the full workflow.
* **Bayesian diagnosis** stays level with it (−0.002, CI −0.014 to 0.005).
* **No Twin ranking** is within 2 points (CI touches zero).

The ranking of methods is stable between one house and ten."""

R['onset'] = """**Analysis — onset cohort (Figure 06).** Here time zero is fault onset, not handover.
* **Clean condition:** every diagnosis-based arm recovers 93–100% (the adaptive model 94%), diagnosis-free 79% and the rule-based HEMS 25%.
* **Realistic condition:** the full workflow falls to **83.1%**. It is below *full + robust when uncertain* (100%), Bayesian diagnosis (99.3%) and no Twin ranking (97.9%).
* **H1 on onset recovery:** the diagnosis-free contrast is not significant (−0.085, CI −0.286 to 0.216; 20 episodes better and 32 worse).
* **H1 on onset comfort:** diagnosis-free is clearly worse, +4.66 °C·h (CI 3.63 to 5.45).

*Interpretation.* **H1 is cohort-dependent.** When the workflow controls the house from the moment of the fault, its SCM
under noise often abstains early. The default single-cause candidate set then sometimes takes a path that misses the
recovery cutoff, even though comfort stays better overall. The robust-when-uncertain arm fixes this: it plans for the worst
case while the SCM abstains, and it is the most consistent arm across both cohorts and both conditions, at +0.4–0.5 cost.
This is a concrete design recommendation that comes out of the experiments."""

R['secondary'] = """**Analysis — comfort heat maps and secondary outcomes (Figures 07).** Rows are scenarios grouped by family, and colour is
mean comfort violation (capped at 25 °C·h).
* **Clean map:** violation is concentrated in heating, cooling and cascade scenarios and in the two delivery-failure scenarios (≈ 55–68 °C·h for every method, because no controller can act when its command is not delivered). In the fault rows, the diagnosis-free, rule-based and adapted controllers show visibly darker cells than the SCM, Bayesian and adaptive arms.
* **Realistic map:** the same pattern, with darker cells everywhere because of sensing noise.

The realistic summary table (disturbed cohorts) separates two comfort tiers:
* the SCM, Bayesian, adaptive and robust arms at **2.3–4.7 °C·h**;
* the arms that collapse to diagnosis-free behaviour at **7.4–8.0 °C·h**.

EV service hardly separates the methods (deadline met 0.91–0.95, shortfall 0.31–0.32 kWh). EV outcomes are driven by
the scenario (charger power, deadline) more than by the controller. The robust arm buys the lowest comfort violation with the
highest cost (12.29) and the highest peak import (6.8 kWh) among the workflow arms. The rule-based HEMS has both the worst comfort
(23.1 °C·h) and a 4× higher peak import (23.6 kWh)."""

R['trajectories'] = """**Analysis — trajectories (Figure 08).**
* **Heating-loss panels:** after the fault (dashed line), the rule-based HEMS lets the house drift to 17–18 °C, and diagnosis-free replanning holds slightly better. The full workflow, and under realistic noise the adaptive model, keep the temperature 2–3 °C higher. No method can return to the 22.5–23.5 °C band with half the heating capacity, which is why these episodes count as *infeasible* in the recovery endpoint but still separate methods on comfort.
* **EV panel:** the rule-based controller charges earliest but stalls below the 90% target, while both planners reach it near the deadline.
* **Cascade:** the full workflow's advantage appears only after the second fault, when its posterior moves to the joint cause.

These single episodes illustrate the mechanism behind the averages. They are not evidence on their own."""

R['8_1'] = """**Analysis — diagnostic accuracy and coverage (Figure 09).** Hour-level scores after onset, reference house.
* **Clean data:** the SCM emits a cause in 80% of representable hours and is right **75.1%** of the time when it does. Only rule diagnosis matches its precision (76.9%), at much lower coverage (54%). The reference-paper diagnosers emit almost always (88–100%) but are right only 42–57% of the time. The DBN and Agentic FDD also raise false alarms in about 8% of healthy hours.
* **Realistic data:** the SCM **collapses to abstention** (coverage 2%, accuracy 13.9% when it emits), and so do rule diagnosis (0.3%) and the DBN (0%).
* **Only the Bayesian diagnoser keeps working under noise:** 64% coverage and 52.5% accuracy.
* **EECL keeps emitting** (91%) but is mostly wrong (10.7%) and raises false alarms in **91% of healthy hours**.

*Interpretation.* The SCM's thresholds were calibrated on noise-free data, and low sensor noise is enough to push most of its
evidence below them. This is the main technical weakness the campaign exposes. III.4 tests the fix."""

R['8_2'] = """**Analysis — accuracy by fault family and time to diagnosis.** Under the realistic condition the Bayesian diagnoser is the most
accurate in almost every family:
* it correctly calls healthy hours healthy 92% of the time;
* it reaches 73% accuracy on cascades;
* it reaches 90–100% on forecast-error, preference-drift and delivery-failure episodes.

The SCM's best families are simultaneous (40%) and cascading (44%) faults.

Time to the exact true cause set:
* **Clean data:** every diagnoser that gets there needs a median of about 5 hours. The SCM reaches it in 59% of episodes; Agentic FDD (85%) and the DBN (79%) reach it more often but less precisely.
* **Realistic data:** only the Bayesian diagnoser still reaches it regularly (68% of episodes). The SCM reaches it in 7% and the DBN never does.

*Implication for P8.2.* Correctness, coverage and speed must be reported together. A diagnoser that is precise when it speaks
but rarely speaks under noise is safe, because it causes no false actions, but it gives the planner little information."""

R['diagnosis'] = """**Analysis — calibration (Figure 10).** In a reliability diagram, a well-calibrated diagnoser follows the diagonal.
* **Clean data:** the SCM is the best calibrated (ECE 0.227), with rule diagnosis next (0.241). The Bayesian diagnoser is moderate (0.336). The reference-paper diagnosers are strongly overconfident (ECE 0.40–0.50): they report about 93–99% confidence at 44–57% accuracy.
* **Realistic data:** the SCM's few emitted probabilities are badly overconfident (ECE 0.974: 97% confidence at 2% accuracy), and so are rule diagnosis (0.999), EECL (0.805) and the DBN (0.629). The Bayesian diagnoser remains as well calibrated as it was on clean data (0.335).

*Conclusion for H2 (secondary outcomes).* On clean data the SCM is the most precise and best-calibrated diagnoser, which supports the
causal design. Under realistic noise it loses both coverage and calibration. The Bayesian diagnoser, which models
observation noise explicitly, is the robust one. This explains why H2b fails on the primary endpoint."""

R['causes'] = """**Analysis — cause families (P8.3).** Onset cohort, realistic condition.
* **Cascading faults separate the methods most:** diagnosis-free and the DBN recover only 12% of cascading episodes, the full workflow 88%, and the Bayesian and robust arms 100%. Their comfort violation is 4.3–6.0 °C·h, against 22 °C·h for the diagnosis-free arm.
* **Simultaneous faults:** 53% (diagnosis-free) vs 82% (full) vs 100% (Bayesian, robust).
* **Intermittent faults:** the only family where diagnosis-free (100%) beats the full workflow (78%). Reacting to a fault that comes and goes can be worse than ignoring it.
* **Out-of-catalogue temperature-sensor bias:** abstaining is the correct answer here. EECL misattributes 99% (clean) and 91% (realistic) of hours to an equipment fault. The SCM withholds a cause in 77% (clean) to 98% (realistic) of hours, the rule and Bayesian diagnosers in 91–100%.
* **Cascade timing:** the SCM, rule and Bayesian diagnosers name the correct joint cause after the second fault (94–100%). Apart from EECL, none names the heating fault alone during the first four hours.

*Implication.* The causal workflow's advantage is largest exactly where the thesis motivates it: multiple and sequential faults.
Its abstention behaviour is the desired one for faults outside its catalogue."""

# ------------------------------------------------------------------ Part III
R['ablations'] = """**Analysis — component ablations (Figure 11).** Each arm changes one component and is paired with the same method
without the change on identical episodes. The figure shows the realistic condition.

*Components that matter:*
* **Twin synchronisation is essential.** An open-loop Twin, never re-synchronised to measurements, loses 7.2 points of recovery when clean (CI −13.6 to −1.6) and **16.2 points under realistic conditions (CI −28.9 to −1.0)**. It also adds +5.3 to +6.4 °C·h of comfort violation. Its lower cost (−0.53) only shows that a Twin that has drifted under-predicts the needed heating.
* **Abstention is useful under noise.** Removing the abstain/unknown status from the robust arm lowers realistic recovery by 15.5 points (CI −40.2 to 0.0) and adds +1.28 °C·h (CI 0.51 to 2.18).

*Components that hurt:*
* **The D2 diagnosis check**, where the LLM re-validates the diagnosis, lowers realistic recovery by 4.9 points (CI −9.1 to −1.3), adds +0.59 °C·h and +3.11 cost, and multiplies gate rejections (+15.8 per episode). The extra check rejects reasonable plans more often than it catches bad ones.

*Components with no measurable effect:* the confounded-state handling and the blocking gate for the workflow arms (all differences exactly zero).

*The gate protects weak controllers:* for the rule-based HEMS the blocking gate adds +58 points of recovery and −20 °C·h when clean (+38 points and −14 °C·h realistic)."""

R['h3'] = """**Analysis — Twin ranking vs Twin synchronisation (Figure 11a).** These two contrasts tell different stories about the Twin.
* **Removing Twin ranking** (candidates in policy order) changes recovery by exactly 0 on the handover cohort and by +0.148 (CI −0.038 to 0.437) on the realistic onset cohort, so **H3 is not supported**. Its only measurable effect is on comfort: +0.04 to +0.50 °C·h worse without ranking, significant in three of four cells.
* **Desynchronising the Twin** costs 7–16 points of recovery and 5–6 °C·h of comfort.

*Interpretation.* The value of the Twin is in **tracking the house's actual state**: synchronisation is what makes the plans feasible.
The value is not in ranking a short list of candidates, because the candidate generator already proposes reasonable options under the
diagnosed cause. The thesis should present the Twin's role this way."""

R['h4'] = """**Analysis — active probing (Figure 11b).** Active probing changes nothing measurable:
* verified recovery differs by exactly 0 in every cohort and condition;
* comfort differs by 0.000 (clean) to +0.007 °C·h (high noise);
* cost differs by −0.010 to +0.022, with CIs including zero.

*Why:* the probe policy (`probe_policy_v2`) issues probes rarely. Under high noise every one of the 256 episodes is probe-eligible
(the passive diagnosis abstains at some point), but only **20 of 256** active runs probe at all. When clean, 162 of 384 do.
The null result therefore reflects a conservative value-of-information threshold more than an uninformative probe. **H4
cannot be supported with this policy.** A more aggressive policy would be a separate, pre-registered study."""

R['sensor_aware'] = """**Analysis — sensor-aware calibration (Figure 12b).** The SCM's thresholds were re-selected on calibration windows under
each sensor-noise model.
* **Low noise:** this repairs much of the damage. The full workflow rises from 90.9% to **95.5%** recovery and the robust arm from 83.8% to 94.8%, with lower comfort violation (4.27 → 3.15 °C·h).
* **High noise:** the plain full workflow gets *worse* (90.5% → 84.5%) while its comfort improves (9.70 → 8.13 °C·h). The robust arm improves (75.0% → 88.1%).

*Interpretation.* Noise-aware thresholds let the SCM emit more diagnoses, which helps when the evidence is good enough. At
high noise, the extra (less reliable) diagnoses help only when the planner also hedges against them. The noise weakness is
therefore only partly fixable by recalibration. The robust planning arm is the more dependable fix, and both should be reported."""

R['timing_onset'] = """**Analysis — fault timing and tariff look-ahead.**
* **Fault timing:** the diagnosis-free comfort penalty shrinks as the fault starts later: **2.8 → 2.2 → 1.3 °C·h** for onsets at 16, 20 and 24 h, with all CIs above zero. Less of the episode is left to suffer, so the size of the H1 comfort effect depends on episode length after onset. The direction does not change.
* **Tariff look-ahead:** compared with a one-hour planner, the tariff look-ahead lowers the full workflow's terminal-adjusted cost (14.43 → 13.43), **halves its peak import (13.7 → 6.8 kWh)** and leaves comfort and EV service unchanged. It raises the raw cost slightly (+0.67), because it pre-charges storage that is credited at the end of the episode.
* **Rule-based HEMS:** it has no planner and is unaffected.

The look-ahead is a validity fix: without it the workflow would look worse on cost and peak than it is."""

R['timing'] = """**Analysis — conditional plans (H-S1), season and seeds.**
* **H-S1:** at equal 3-h look-ahead, committing to a conditional 3-step plan gives no recovery gain (+0.008, CI 0 to 0.024 clean; 0 under high noise) and no comfort gain, and it costs **+0.44 more** on clean data (CI 0.30 to 0.58). Plans stop early for two main reasons: the previous step was not verified (2,252 times under high noise), or the diagnosis changed (1,258). A committed plan rarely survives contact with a changing belief. H-S1 is a negative supplementary result, as recorded on 2026-12-01.
* **Season:** the diagnosis-free comfort penalty is positive in every season (2.4–3.8 °C·h) and largest in autumn and winter. Bayesian and DBN diagnosis gain slightly on the SCM in winter and spring.
* **Seeds:** the high-noise comfort contrast has the same direction and similar size for both seeds (+1.60 and +1.93 °C·h). The results are not an artefact of one noise realisation."""

# ------------------------------------------------------------------ Part IV
R['robustness'] = """**Analysis — robustness (Figure 12, P8.9).** The full workflow's recovery is 100% clean, 91% under either noise level,
100% under device-Twin or plant thermal mismatch, and **81% under the realistic combination**. Its comfort violation grows from
2.1 to 9.7 °C·h under high noise.
* **Most robust arms:** *full + robust when uncertain* keeps 100% under the realistic combination, and the Bayesian diagnoser 99%.
* **Weak arms:** diagnosis-free, rule diagnosis and DBN stay at 65–79% throughout.
* **Model mismatch vs noise:** the adaptive model handles device-Twin mismatch best on comfort (3.0 °C·h, vs 5.7 for full). Plant thermal mismatch hurts it (78%).

*Why "realistic" recovery differs between sections.* Three numbers describe the same condition on different episode sets:
* 98.9%: handover cohort (II.1), taking over at onset + 3 h;
* 83.1%: onset cohort with all 24 scenarios (II.4);
* 81.1%: here, onset cohort restricted to the 16 robustness scenarios.

They are not contradictory. Each contrast in this notebook pairs methods on the same episode set.

*Mechanism.* In the diagnostic table, SCM coverage drops from 80% (clean) to 5% (low noise), 0% (high noise) and 2% (realistic),
while its *unknown* share rises to 66–87%. The DBN shows the same collapse. The Bayesian diagnoser keeps 49–73% coverage.
Sensor noise, not model mismatch, is what breaks the causal diagnoser. Thermal mismatch alone leaves the SCM working, at 58% coverage."""

R['adaptive'] = """**Analysis — adaptive-model baseline (H2c).** This competitor re-estimates five device parameters online, with no causal
model and no abstention. Its recovery deficit against the full workflow is small: −5.6 points clean, −2.8 realistic, 0 under device-Twin mismatch. The exception
is **plant thermal mismatch, where it loses 22 points**. It is *better* than the full workflow on comfort under device-Twin
mismatch (−2.6 °C·h), which is exactly the parameter drift it is designed to track. The per-scenario table shows the pattern:
* it wins on the moderate heating loss (−1.9 °C·h);
* it loses on full heating loss, cascades and the out-of-catalogue sensor bias (+1.6 to +2.3 °C·h), where a parameter-only model is structurally wrong.

*Interpretation.* The adaptive model is a serious competitor. It is strongest where the fault is a parameter change and
weakest where the fault changes the structure of the problem. The thesis should report it as the closest non-causal baseline. H2c
is positive on the handover cohort (+0.163) but not significant after Holm correction."""

R['paper'] = """**Analysis — adapted literature controllers (Figure 13).** Each paper baseline runs only on the scenarios its paper covers.
* **El Makroum et al.** (EV scenarios) recovers in 9% of recoverable episodes, against 100% for the full workflow (−0.91, CI −0.97 to −0.85, 10 houses). It is cheaper (−1.16), but its comfort violation is 22 °C·h, close to the rule-based HEMS. It does slightly better than the rule-based HEMS on EV shortfall (−0.15 kWh).
* **LA-UPAHEM** (thermal comfort and preference scenarios), after the adapter fix, recovers in **10%** of recoverable episodes (−0.84, CI −0.91 to −0.77) with **74.4 °C·h** of comfort violation (+72.7 vs full, CI 56.6 to 91.0). It is cheaper (−1.95), but that interval includes zero (−5.06 to 0.55). Its actors under-heat and under-cool, as their calibration-window comfort (I.6) already showed. EV service is now identical to the other methods (shortfall 0), because the EV follows the shared v1 charging rule.
* **What the adapter fix changed:** before it, the gate held LA-UPAHEM idle in 8.9 of 18 controlled hours per run. That produced an artificial 9.4 kWh EV shortfall, 83.7 °C·h of comfort violation and a −5.96 "saving" from heating being off. After the fix, holds are 0.0 per run (0.06 realistic). The baseline is now judged on its own commands, and its comfort deficit remains large.
* **Realistic condition:** the reference house only, because the comparators were run there only. The direction is the same, and this house had no gate holds before the fix, so its numbers are unchanged.

*Interpretation and fidelity.* Both papers address different problems (EV scheduling; preference adaptation) and neither has a
fault model. Their poor recovery is therefore expected and is not a criticism of the original methods. The numbers reflect the adaptation to this
contract, 72-h episodes and scripted role answers as much as the methods themselves. They must be reported with the fidelity
notes in `docs/research/LA_UPAHEM_ADAPTATION.md`, `EL_MAKROUM_ADAPTATION.md` and `BASELINE_FIDELITY.md`."""

R['houses'] = """**Analysis — ten-house generalisation (Figure 14).** On clean data the full workflow recovers **96–100%** of
recoverable episodes in every development house. Diagnosis-free recovers only 67–79%.
* **H1 in every slice:** the H1 deficit is −0.257 overall and between −0.24 and −0.27 in each climate. The CI excludes zero in every climate and in every individual house (right panel).
* **Comfort by climate:** the penalty for diagnosis-free is largest in the heating-dominated Vermont houses (+3.8 °C·h) and smallest in mild California (+1.7).
* **Rule-based HEMS by climate:** its deficit ranges from −0.65 (mild) to −0.96 (heating-dominated), with +34.6 °C·h comfort violation in Vermont.
* **Ties:** Bayesian and DBN diagnosis tie the full workflow on clean data in every climate (within 0.5 points).

*Implication.* The main effect is not a property of one building or one climate. Climate changes how much comfort is at stake, not
which method wins. The three held-out test houses are the real out-of-sample check (Part VII)."""

# ------------------------------------------------------------------ Part V
R['live_pilots'] = """**Analysis — live pilots.** Every live receipt completed all its paired episodes.
* **`gpt-6-luna`** reproduces the scripted outcome exactly on the 6-episode pilot (comfort 1.107 vs 1.107 °C·h, cost 7.257 vs 7.257) with 0 fallback hours.
* **Jev** achieves *lower* comfort violation than the scripted stand-in (0.98 vs 1.11) at almost equal cost.
* **Claude Sonnet 5.5 and Gemini**, under the older single-route D1 prompt (receipts tagged `d1-single-route-v1`), show about 2 units higher cost and 57–63 fallback hours. The causes differ:
  * for Claude, mostly unanswered calls (30% provider-unavailable);
  * for Gemini, mostly abstentions at D1 (29% of calls).

  Both caused safe fallbacks, not bad commands: no run produced a safety violation. Those abstentions motivated the two-route D1 prompt approved on 2026-12-03, and all repeat receipts use it.
* **Repeat receipts:** under the current prompt (2 episodes × 3 repeats), live comfort stays within 0.21 °C·h of scripted for every model except Jev, which is better by 0.14–0.30. Live cost stays within 0.82.

*Interpretation.* The scripted stand-in is a faithful proxy for a capable live model on these decisions. The main live risk is
provider availability, not decision quality."""

R['live_repeat'] = """**Analysis — repeatability (Figure 17b).** With the same episode, prompt and model, how often do the repeats make the same
decision? Each value comes from 2 episodes × 3 repeats, about 36 decision hours per model, so differences of a few points
between models are within sampling noise.

| Model | Repeat consistency | Twin agreement | Calls not answered |
|---|---|---|---|
| Gemini 3.8 Flash | 0.97 | 0.99 | 0.5% |
| Jev 1.14 | 0.94 | 0.80 | 0% |
| `gpt-6-luna` | 0.89 | 0.96 | 0% |
| Qwen 3.6 | 0.83 | 0.94 | 0% |
| Claude Sonnet 5.5 | 0.69 | 0.86 | 3.9% |
| DeepSeek v4.1 Flash | 0.64 | 0.76 | **10.4%** |

* **Why the last two rank lower:** unanswered calls fall back to the safe default and so count as disagreements. Part of their lower consistency is availability, not reasoning.
* **Jev** often departs from the Twin's top choice (agreement 0.80), deliberately and consistently. Its departures lowered comfort violation in the pilot.
* **Safety and cost:** no model caused a safety violation. Inference cost ranges from about 36k (Jev) to 76k (Claude) tokens per episode, with median latency of 1.3–13 s per call. All are well inside the hourly decision interval.

*Implication for P8.11.* Backbone choice matters more for stability and cost than for outcome. A held-out backbone comparison is
still missing."""

R['live_h1'] = """**Analysis — live replication of H1 (Figure 17c).** With `gpt-6-luna` driving both arms on all 40 clean handover episodes
(80 runs, 1,956 model events, no failures), the full workflow verifies recovery in **8 more of the 32 recoverable episodes**
than diagnosis-free replanning: **+0.250 (CI 0.129 to 0.341)**, and never fewer. This is identical to the scripted stand-in on the same
episodes. Comfort improves by 2.5 °C·h (CI −3.8 to −1.2), at +0.31 cost.

Live and scripted runs agree on verified recovery in **100% of the 80 runs**, and differ in comfort by only +0.07 °C·h on
average.

*Interpretation.* The H1 effect is not an artefact of the scripted stand-in: a live LLM in the decision loop produces the same
causal advantage. The scope is one model, one house, the clean condition and 40 development episodes. The realistic-condition and
held-out live replications remain future work."""

# ------------------------------------------------------------------ Part VI
R['gate'] = """**Analysis — safety-gate outcomes (Figure 15b).**
* **No physical blocks or model fallbacks for any workflow arm.** The gate's work for these arms is *flagging* service risk (9–18 per 100 controlled hours; such commands are dispatched unchanged as best effort) and catching *planner-infeasible* output (3–13 per 100 hours).
* **The 7.41 per 100 hours of injected scenario faults** (delivery failure, stale plan) is identical across methods, as it should be.
* **The rule-based HEMS** is flagged in 87–88 of every 100 controlled hours and physically blocked in 1–2.
* **The adapted literature controllers** have no Twin-ranked candidates and are flagged for service risk in 86–97 of every 100 controlled hours. After the LA-UPAHEM adapter fix (IV.3), physical blocks are 0–0.35 per 100 hours.
* **EECL** drives the most planner-infeasible events under realistic noise (12.9 per 100 hours), consistent with its false alarms (II.7).
* **Arms that collapse to diagnosis-free behaviour** show *fewer* gate events under noise, because they attempt less.

The gate is an independent backstop that is rarely needed by the workflow, and constantly needed by a controller without a fault model."""

R['replay'] = """**Analysis — counterfactual regret replay (Figure 16b, P8.14).** Every alternative candidate the planner offered was replayed
on the plant from the common state, with the method's own recorded actions as the frozen 3-h continuation.
* The chosen action had **zero regret in 91.6% of 856 assessable decision hours**. Where regret exists it is mostly on the comfort and EV components (72 hours), and the mean cost regret is small (0.09).
* **17.7% of command changes were avoidable:** repeating the previous command would still have met every requirement. This is a measurable "unnecessary intervention" rate for P8.5.
* **The weakest scenario** is the moderate heating loss (`heating_capacity_065`): 68% zero regret and 30% avoidable changes. Here the planner over-reacts to a fault the house could partly absorb.

*Caveat.* This is finite-candidate regret, not global optimality, and the 3-h horizon is still a development parameter."""

R['20_1'] = """**Analysis — computational overhead.** With the scripted model, a full-workflow decision takes about **127 ms per controlled
hour**. Of that, diagnosis and Twin ranking add about 40–50 ms over optimizer-only (75 ms) and no-Twin-ranking (88 ms). Causal candidates
(187 ms) and especially the 3-h look-ahead and conditional plans (about 500–580 ms) are the expensive options. A live LLM call adds
1–13 s of median latency per call (V.2). All of this is far below the 1-hour control interval, so computation is not a practical
constraint on any method studied. Only the look-ahead variants would matter on low-power home hardware."""

# ------------------------------------------------------------------ Part VII
R['verdict'] = """**Analysis — hypothesis verdicts (Figure 18).**

| Hypothesis | Development verdict | Why |
|---|---|---|
| **H1** | **Supported on the primary handover cohort** | reference house +0.228, 10 houses +0.140, live model +0.250, all CIs above zero |
| H1 (onset cohort) | Not supported on recovery | +0.085, CI −0.216 to 0.286; comfort still favours the full workflow by 4.7 °C·h |
| H2a | Supported | the rule diagnoser collapses under noise |
| H2b | Not supported (opposite direction) | the Bayesian diagnoser is equal or slightly better (−0.011, CI −0.029 to 0.000); the interval touches zero, so "reversed" is not established |
| H2c | Not supported after Holm correction | positive (+0.163) but not significant |
| H3 | Not supported | exactly 0 on recovery; Twin *synchronisation*, not ranking, carries the benefit |
| H4 | Not supported | the probe policy rarely probes |
| H-S1 | Not supported | no recovery gain, +0.44 cost |

All verdicts are development evidence. They become confirmatory only after the P8 protocol is frozen and the held-out windows
and test houses are run."""

R['findings'] = """## VII.2 Key findings and deductions
1. **Causal planning improves recovery after faults (H1).** On the primary handover cohort the full workflow verifies recovery in 98.9% of
   recoverable realistic episodes vs 76.1% for diagnosis-free replanning (+0.228, CI 0.114 to 0.304). The effect holds in all 10
   houses and 3 climates (−0.140 realistic, −0.257 clean), in the already-violating subgroup, and with a live LLM
   (+0.250, 100% live–scripted agreement).
2. **The mechanism is uncertainty-aware planning, not named diagnoses.** Under realistic noise the SCM names a cause in only 2% of
   hours. The benefit comes from planning over the posterior while it withholds a cause. The contribution should be framed accordingly.
3. **H1 is cohort-dependent.** Controlling from fault onset under noise, the plain workflow's recovery advantage disappears
   (comfort still favours it by 4.7 °C·h). The *robust when uncertain* variant restores it (100% in both cohorts, +0.4–0.5 cost)
   and is the recommended configuration.
4. **A Bayesian diagnoser is at least as good as the SCM (H2b reversed).** It is the only diagnoser that keeps working under sensor
   noise (64% coverage, ECE 0.335). The SCM is the most precise and best-calibrated diagnoser on clean data but collapses under
   noise. This is the main technical weakness, only partly repaired by sensor-aware calibration.
5. **Twin synchronisation is essential (−7 to −16 points when removed). Twin ranking (H3), active probing (H4), conditional plans
   (H-S1), confounded-state handling and the D2 diagnosis check add nothing or hurt.** These are honest negative results.
6. **The causal workflow's advantage is largest for cascading and simultaneous faults** (88% vs 12% recovery for cascades), and its
   abstention is the right behaviour for faults outside its catalogue.
7. **The adaptive-model baseline is the closest non-causal competitor.** It is strong for parameter drift and weak for structural faults.
   The adapted literature controllers recover far less (El Makroum 9%, LA-UPAHEM 10%), within the limits of their adaptation. An
   adapter defect that idled LA-UPAHEM in half its hours was found and fixed in the audit, and its runs were re-executed.
8. **Safety holds everywhere:** 0 physical and 0 authority violations in 170,176 runs. The gate matters for weak controllers
   (+58 points for the rule-based HEMS), not for the workflow.
9. **Decisions are mostly regret-free (91.6%), but 17.7% of command changes were avoidable.** There is room to reduce unnecessary
   interventions.
10. **Live LLMs behave like the scripted stand-in.** Repeat consistency ranges from 0.64 to 0.97 across six models. Provider availability is the
    main live risk."""

R['limitations'] = """## VII.3 Limitations and threats to validity
* **Development data only.** The eight development windows were used to design and to read the analysis. The held-out windows and
  three test houses are locked (P8 protocol not frozen), so every estimate is optimistic and no result is confirmatory.
* **Scripted LLM stand-in in the campaign.** Live models appear only in Part V, with small samples (2–6 pilot episodes per model;
  live H1 on one model, one house, the clean condition only).
* **Small inference units.** Reference-house contrasts rest on 5–8 physical windows. The intervals are honest but wide, and several CIs
  touch zero.
* **Simulation only.** The plant is CityLearn 3.2.0 with synthetic fault injection. The plant–Twin mismatch is a calibrated thermal bias, not field
  data, and Twin parity is nominal-window parity.
* **Adapted baselines.** El Makroum and LA-UPAHEM are adaptations to this contract and episode length. Their numbers are not those of the
  original papers. LA-UPAHEM's runs were re-executed after the audit fix (commit c920cdf), so its runs carry a newer code version
  than the rest of the campaign. The change touches only that controller's code path.
* **Missing labels and runs.** There are no oracle labels for the paper baselines on the nine non-reference houses under the realistic condition. Agent topologies
  (P8.6) and the language interface end-to-end (P8.15) were not run.
* **Live data quality.** 10.4% (DeepSeek) and 3.9% (Claude) of live calls went unanswered and fell back to the safe default."""

R['status'] = """## VII.4 Task status after this notebook
Nothing is ticked complete: the held-out data are locked and the P8 protocol is not frozen.

| Task | Status | Evidence in this notebook |
|---|---|---|
| P7.9 | Open | Development decision traces exist; gate thresholds not frozen. |
| P7.19, P7.20 | Open | Dashboard/backend work, not addressed here. |
| P8.1 | Open — needs approval | Scenarios, seeds and cohorts defined (I.2, I.6, I.7); freeze not approved. |
| P8.2 | Development evidence | II.7 (accuracy, coverage, ECE, false alarms, time to diagnosis). |
| P8.3 | Development evidence | II.8 (single, simultaneous, cascading, intermittent, sensor). |
| P8.4 | Development evidence (null) | III.3; the probe policy rarely probes. |
| P8.5 | Development evidence | II.1–II.5, VI.1, VI.2 (recovery, safety, cost, comfort, avoidable changes). |
| P8.6 | Open | Topologies not compared. |
| P8.7 | Open | *Direct LLM scheduling vs LLM-orchestrated optimisation* has not been run beyond the earlier smoke receipts (`reports/setup/direct_llm_*`). Part V is live-model evidence for the workflow (P8.11), not this comparison. |
| P8.8 | Development evidence | III.1–III.6 ablations. |
| P8.9 | Development evidence | IV.1, III.4 (noise, Twin mismatch, plant thermal mismatch, OOD sensor bias). |
| P8.10 | Development evidence | Paired window-cluster bootstrap, Holm preview, negative results reported. |
| P8.11 | Partial | Six-backbone repeatability (V.2) and live H1 with one backbone (V.3); Jev LLM-only/Replace/Cascade needs frozen Jev gates (P7.9); held-out backbone comparison missing. |
| P8.12 | Implemented (development) | Formula scorer used for every run; fixtures in tests (I.4). |
| P8.13 | Open — needs approval | Contrasts previewed (II.2); not frozen. |
| P8.14 | Development evidence | VI.2; horizon not frozen. |
| P8.15 | Partial | Cohort-separated results throughout; language interface end-to-end not run. |
| P9.x | Open | This notebook and the report feed P9.5/P9.6. |"""

R['heldout_data'] = "**Analysis — held-out data and run completion.** The held-out campaign `heldout_v1` ran **78,720 runs**:\n* **Handover cohort:** 32,640 runs, clean and realistic.\n* **Onset cohort:** 23,040 runs in the realistic condition and 23,040 in the clean condition.\n* **Scope:** 15 methods, 4 houses, 8 test windows and 2 seeds.\n\n**Incomplete runs.** Two runs did not complete. Both are supplementary diagnoser reruns (DBN and EECL, TX house). They hit a transient\nWindows file-read error (`OSError 22`) on a configuration file. Both are *reactive, infeasible* episodes, which never enter the\nverified-recovery denominator, so they cannot change any estimate below. Per the frozen failure policy they stay in the data as failures.\nNo episode is unassessed.\n\n**One disclosed deviation.** The three reference-paper diagnosers (DBN, EECL, Agentic FDD) need a per-house fit. That fit had not been\nrun for the test houses before the campaign, so their 11,808 runs on test houses stopped at start-up.\n* The fit was then made by the same rules, on the test houses' fit and calibration windows only. It is stored in\n  `reference_diagnosers_v1_test.json`; the frozen file is unchanged.\n* The 11,808 runs were rerun under the frozen rerun rule (failure before the first controlled hour, one rule for all methods).\n* Every rerun is logged in `reports/experiments/heldout_v1_reruns.json`, and the original failed records are kept.\n* These diagnosers are not in the confirmatory family, so H1–H4 are unaffected.\n* Code versions: 66,912 runs come from commit 1d93ec0 and the 11,808 reruns from a1b522c. Both are clean commits.\n\n**Cohort size.** The realistic handover cohort on the reference house has **141 reactive, recoverable episodes** in the 8 test windows,\nagainst 92 in development (all 8 test windows contribute; 5 did in development). The primary test therefore has more evidence than the\ndevelopment preview."

R['heldout_confirmatory'] = "**Analysis — the confirmatory test (Figure 19).** Diamonds mark the development estimates.\n\n| Hypothesis | Held-out estimate (95% CI) | p | Frozen verdict | Development |\n|---|---|---|---|---|\n| **H1** full − diagnosis-free | **+0.255 (+0.155 to +0.351)** | one-sided < 0.0001 | **supported** | +0.228 |\n| H2a full − rule diagnosis | +0.255 (+0.155 to +0.351) | Holm < 0.0001 | **supported** | +0.228 |\n| H2b full − Bayesian diagnosis | +0.035 (−0.091 to +0.197) | Holm 0.78 | not supported | −0.011 |\n| H2c full − adaptive model | +0.298 (+0.070 to +0.512) | Holm 0.017 | **supported** | +0.163 (n.s.) |\n| H3 full − no Twin ranking | +0.035 (0.000 to +0.090) | Holm 0.29 | not supported | 0.000 |\n| H4 active − passive (probe-eligible) | 0.000 (0.000 to 0.000) | Holm 1.00 | not supported | 0.000 |\n| H1 onset (co-primary) | **+0.236 (+0.192 to +0.287)** | one-sided < 0.0001 | **supported** | +0.085 (n.s.) |\n\n**Reading.**\n1. **H1 is confirmed on unseen data.** The full workflow verifies recovery in 94.3% of recoverable realistic episodes, against 68.8% for\n   diagnosis-free replanning. The effect is slightly larger than in development and its interval is well clear of zero.\n2. **The onset co-primary is also confirmed.** In development this result was not significant. On the held-out windows the full workflow\n   recovers in 96.3% against 72.8%. The development null was therefore a property of those particular windows, not of the method.\n3. **H2a** is confirmed for the same reason as in development: under realistic noise the rule diagnoser collapses to diagnosis-free behaviour.\n   It recovers in 68.8% of episodes, exactly as often as diagnosis-free replanning.\n4. **H2c becomes significant.** The adaptive model recovers in only 64.5% of episodes on these windows. It re-estimates device parameters but\n   has no notion of an unknown or structural fault, and the test windows contain more of the episodes where that matters.\n5. **H2b, H3 and H4 are not supported**, as the development data predicted.\n   * The Bayesian diagnoser (90.8%) is statistically indistinguishable from the SCM workflow.\n   * Twin ranking adds at most a few points.\n   * Probing changes nothing on the recovery endpoint: 774 of 5,248 active runs probed at least once, without any recovery difference.\n   * Under the 2026-12-01 sample-size decision, these three are estimates, not evidence of zero effect.\n\n*Implication.* The thesis's central claim survives the pre-registered test: causal, uncertainty-aware replanning recovers more often than\ndiagnosis-free, rule-diagnosis and adaptive-model replanning. The claim that the SCM beats a well-specified Bayesian diagnoser is not\nsupported, and the thesis must say so."

R['heldout_houses'] = '**Analysis — generalisation to the held-out test houses (Figure 20, estimation only).**\n\n| Scope | full − diagnosis-free |\n|---|---|\n| Reference house (CA), realistic | +0.255 (+0.155 to +0.351), 141 episodes |\n| Test house VT 355180 (cold), realistic | +0.268 (+0.214 to +0.304), 112 episodes |\n| Test house CA 43404 (mild), realistic | +0.137 (+0.041 to +0.247), 168 episodes |\n| Test house TX 523457 (hot), realistic | +0.075 (0.000 to +0.200), 67 episodes in 3 windows |\n| All 4 houses, realistic (two-stage) | **+0.193 (+0.100 to +0.272)** |\n| All 4 houses, clean (two-stage) | +0.267 (+0.229 to +0.306) |\n| Onset cohort, all 4 houses, realistic | +0.178 (+0.108 to +0.251) |\n\n**Reading.**\n* **The direction is the same in every house and every condition.** The full workflow is at 94–100% recovery in all four houses.\n* **The size of the effect depends on how badly diagnosis-free replanning does.** In the cold Vermont house heating faults are costly, and\n  diagnosis-free replanning recovers only 71%. In the hot Texas house it already recovers 93% of the few recoverable episodes, which leaves\n  little room. That interval touches zero and rests on only 3 windows.\n* **The pooled four-house estimate (+0.193) sits between the development ten-house estimate (+0.140) and the reference-house estimate.**\n  Its interval is clear of zero although only four houses are resampled.\n\n*Implication.* The effect is not specific to the development house or the development windows. It is largest where comfort faults are most\nconsequential (heating-dominated climates) and smallest where the baseline is already close to the ceiling.'

R['heldout_methods'] = '**Analysis — all methods on the held-out primary cohort (Figure 21).**\n* **The ranking matches development.**\n  * Top: the robust-when-uncertain workflow (99.3%), the full workflow (94.3%), posterior-support candidates (91.5%), the Bayesian diagnoser (90.8%) and no Twin ranking (90.8%).\n  * Middle: Agentic FDD, DBN, rule diagnosis, diagnosis-free and optimizer-only, all at 68.8%.\n  * Bottom: the adaptive model (64.5%), EECL (57.4%) and the rule-based HEMS (15.6%).\n* **Robust when uncertain** is again the best configuration. It recovers 99.3% on the handover cohort and 100% on the onset cohort.\n* **The reference-paper diagnosers** (DBN, Agentic FDD) recover exactly as often as diagnosis-free replanning: under realistic noise\n  they rarely commit to a cause. EECL is worse, because its learned structure on the reference house fires on the wrong channels.\n* **Secondary endpoints** (full vs diagnosis-free, all fault episodes, reference house, realistic):\n  * Comfort is 3.48 °C·h better (CI 2.47 to 4.60).\n  * The EV deadline is met slightly more often (+0.026).\n  * The price is a **higher energy cost of 0.46 per episode** (CI 0.30 to 0.65), the same trade-off as in development.\n* **Safety:** 0 physical and 0 authority violations in all 78,720 held-out runs.\n\n*Implication.* Every development conclusion about the method comparison replicates out of sample, including the cost of the comfort gain.'

R['verdict'] = "**Analysis — hypothesis verdicts (Figure 18).**\n\n| Hypothesis | Development | **Held-out (confirmatory, frozen rules)** |\n|---|---|---|\n| **H1** (primary) | supported (+0.228) | **supported, +0.255 (CI 0.155 to 0.351), p < 0.0001** |\n| H1 (onset cohort, co-primary) | not supported (+0.085) | **supported, +0.236 (CI 0.192 to 0.287)** |\n| H2a (vs rule diagnosis) | supported | **supported**, p_Holm < 0.0001 |\n| H2b (vs Bayesian diagnosis) | not supported (−0.011) | **not supported**, +0.035, p_Holm 0.78 |\n| H2c (vs adaptive model) | not supported after Holm (+0.163) | **supported**, +0.298, p_Holm 0.017 |\n| H3 (Twin ranking) | not supported (0) | **not supported**, +0.035, p_Holm 0.29 |\n| H4 (active probing) | not supported (0) | **not supported**, 0, p_Holm 1.00 |\n| H-S1 (conditional plans) | not supported | not part of the confirmatory plan |\n\nThe held-out column is the thesis's confirmatory result. Development verdicts that changed:\n* the onset cohort became significant;\n* H2c became significant after Holm correction.\n\nNo hypothesis that was supported in development failed on the held-out data."

R['findings'] = "## VIII.2 Key findings and deductions\n1. **Causal planning improves recovery after faults: H1 is confirmed on held-out data.**\n   * Primary test: on the pre-registered realistic handover cohort, 8 unseen windows, the full workflow verifies recovery in 94.3% of\n     recoverable episodes, against 68.8% for diagnosis-free replanning (+0.255, CI 0.155 to 0.351, p < 0.0001).\n   * The onset co-primary is also confirmed (+0.236).\n   * The effect holds in the three unseen test houses (pooled +0.193, all four houses positive).\n   * In development it held in 10 houses (+0.140) and with a live LLM (+0.250).\n2. **The mechanism is uncertainty-aware planning, not named diagnoses.** Under realistic noise the SCM names a cause in only 2% of\n   hours. The benefit comes from planning over the posterior while it withholds a cause. The contribution should be framed accordingly.\n3. **The causal workflow also beats the adaptive-model baseline (H2c confirmed, +0.298 held-out).** Online parameter re-estimation\n   without a notion of unknown or structural faults is not enough.\n4. **The SCM does not beat a well-specified Bayesian diagnoser (H2b not supported in development or held-out).** The Bayesian\n   diagnoser is the only diagnoser that keeps working under sensor noise. The SCM is the most precise and best-calibrated on clean data\n   but collapses under noise. This is the main technical weakness, only partly repaired by sensor-aware calibration.\n5. **The *robust when uncertain* variant is the recommended configuration.** It recovered 99–100% in both cohorts in development and\n   on held-out data, at a small cost premium.\n6. **Twin synchronisation is essential (−7 to −16 points when removed). Twin ranking (H3), active probing (H4), conditional plans\n   (H-S1), confounded-state handling and the D2 diagnosis check add nothing or hurt.** H3 and H4 stayed null on held-out data. These\n   are honest negative results.\n7. **The causal workflow's advantage is largest for cascading and simultaneous faults** (88% vs 12% recovery for cascades, development),\n   and its abstention is the right behaviour for faults outside its catalogue.\n8. **The adapted literature controllers recover far less** (El Makroum 9%, LA-UPAHEM 10%, development), within the limits of their adaptation.\n   An adapter defect that idled LA-UPAHEM in half its hours was found and fixed in the audit, and its runs were re-executed.\n9. **Safety holds everywhere:** 0 physical and 0 authority violations in 170,176 development and 78,720 held-out runs. The gate matters\n   for weak controllers (+58 points for the rule-based HEMS), not for the workflow.\n10. **The comfort gain costs energy:** about +0.46 per episode on held-out data, as in development. Decisions are mostly regret-free\n    (91.6%), but 17.7% of command changes were avoidable (development).\n11. **Live LLMs behave like the scripted stand-in** (development). Repeat consistency ranges from 0.64 to 0.97 across six models.\n    Provider availability is the main live risk."

R['limitations'] = "## VIII.3 Limitations and threats to validity\n* **Development data reused for design.** Parts II–VI used the development windows both to design and to read the analysis, so those\n  estimates are optimistic. The held-out test (Part VII) removes this bias for the frozen hypotheses only. Ablations, robustness\n  conditions and literature comparisons beyond Part VII remain development evidence.\n* **Scripted LLM stand-in in both campaigns.** The confirmatory result is for the workflow with the scripted stand-in. Live models appear\n  only in Part V, with small samples (2–6 pilot episodes per model; live H1 on one model, one house, development windows, clean condition).\n  A held-out live replication was not run.\n* **Small inference units.** The primary test rests on 8 physical windows of one house, the reference house, which was a development house;\n  only its windows are new. H2b, H3 and H4 are underpowered at 8 windows (sample-size decision 2026-12-01). The test-house estimates rest on\n  3–8 windows each, and the four-house pooled interval resamples only four houses.\n* **Held-out deviation.** The per-house fit of three supplementary diagnosers was missing at the start of the held-out campaign. It was fitted\n  by the frozen rules on non-test windows and their runs were rerun under the frozen rerun rule, with a log. Two supplementary runs failed\n  on a transient file error; both are outside the recovery denominator.\n* **Simulation only.** The plant is CityLearn 3.2.0 with synthetic fault injection. The plant–Twin mismatch is a calibrated thermal bias, not field\n  data, and Twin parity is nominal-window parity.\n* **Adapted baselines.** El Makroum and LA-UPAHEM are adaptations to this contract and episode length. Their numbers are not those of the\n  original papers. LA-UPAHEM's runs were re-executed after the audit fix (commit c920cdf), so its runs carry a newer code version\n  than the rest of the development campaign. The change touches only that controller's code path.\n* **Missing labels and runs.** There are no oracle labels for the paper baselines on the nine non-reference houses under the realistic\n  condition. Agent topologies (P8.6), direct LLM scheduling vs LLM-orchestrated optimisation (P8.7) and the language interface end-to-end\n  (P8.15) were not run.\n* **Live data quality.** 10.4% (DeepSeek) and 3.9% (Claude) of live calls went unanswered and fell back to the safe default."

R['status'] = '## VIII.4 Task status after this notebook\n\n| Task | Status | Evidence in this notebook |\n|---|---|---|\n| P7.9 | Open | Development decision traces exist; gate thresholds not frozen. |\n| P7.19, P7.20 | Open | Dashboard/backend work, not addressed here. |\n| P8.1 | **Done** | Protocol frozen and approved 2026-12-05 (`protocol_freeze_v1.json`, 32 hash-locked files), committed before any test run (VII). |\n| P8.2 | Done (development + held-out family) | II.7; H2a–H2c confirmatory verdicts in VII. |\n| P8.3 | Development evidence | II.8 (single, simultaneous, cascading, intermittent, sensor). |\n| P8.4 | **Done** (null result) | III.3; H4 on the predeclared probe-eligible cohort under the frozen policy, not supported on held-out data (VII). |\n| P8.5 | Done | II.1–II.5, VI.1, VI.2; held-out recovery, comfort, cost, EV and safety in VII. |\n| P8.6 | Open | Topologies not compared. |\n| P8.7 | Open | *Direct LLM scheduling vs LLM-orchestrated optimisation* has not been run beyond the earlier smoke receipts (`reports/setup/direct_llm_*`). |\n| P8.8 | Development evidence | III.1–III.6 ablations. |\n| P8.9 | Development evidence | IV.1, III.4 (noise, Twin mismatch, plant thermal mismatch, OOD sensor bias); realistic condition held-out in VII. |\n| P8.10 | Done for H1–H4; Jev pending | Frozen confirmatory analysis (`analyze_heldout.py`), Holm family, failures and negative results reported (VII); Jev contrasts need P7.9. |\n| P8.11 | Partial | Six-backbone repeatability (V.2) and live H1 with one backbone (V.3); Jev modes need frozen Jev gates (P7.9); held-out backbone comparison missing. |\n| P8.12 | Done | Formula scorer used for every run; fixtures in tests (I.4). |\n| P8.13 | Done for H1–H4; Jev pending | H1–H4 contrasts, clustering, multiplicity and sample size frozen before the held-out run (VII); the Jev margin (5 points) is approved but Jev inference waits for P7.9. |\n| P8.14 | Development evidence | VI.2; horizon not frozen. |\n| P8.15 | Partial | Cohort-separated results throughout; language interface end-to-end not run. |\n| P9.x | Open | This notebook and the report feed P9.5/P9.6. |'

R['status'] = '## VIII.4 Task status after this notebook\n\n| Task | Status | Evidence in this notebook |\n|---|---|---|\n| P7.9 | **Done** | IX.5: 3,870 replay-labelled Jev decisions; D5 gate (accept all), no gate at D1/D2; development comparison; Jev at D1 frozen and tested on fresh held-out seeds (H5 supported). |\n| P7.19, P7.20 | Open | Dashboard/backend work, excluded for now. |\n| P8.1 | **Done** | Protocol frozen and approved 2026-12-05 (`protocol_freeze_v1.json`, 32 hash-locked files), committed before any test run (VII). |\n| P8.2 | **Done** | II.7; H2a–H2c confirmatory verdicts in VII; held-out diagnostic accuracy, coverage and calibration (IX.8). |\n| P8.3 | **Done** | II.8 (development) and the held-out cause-structure table (IX.8). |\n| P8.4 | **Done** (null result) | III.3; H4 on the predeclared probe-eligible cohort under the frozen policy, not supported on held-out data (VII). |\n| P8.5 | **Done** | II.1–II.5, VI.1, VI.2; held-out recovery, comfort, cost, EV and safety in VII; held-out unnecessary interventions by frozen replay (IX.8). |\n| P8.6 | **Done** (development, live) | IX.4: centralised, hierarchical and decentralised topologies, 40 episodes × 2 arms each. |\n| P8.7 | **Done** (development, live) | IX.3: direct LLM scheduling vs the orchestrated workflow, same model, 40 episodes. |\n| P8.8 | Done (development) | III.1–III.6 and the completed ablation study in IX.1 (handover cohort, robustness conditions, nine houses). |\n| P8.9 | **Done** | IV.1, III.4, IX.1, IX.2: drop explained (two window-seed pairs + strict endpoint); comfort handler tested on fresh held-out seeds (comfort improved, recovery not); Kalman filter + uncertainty margin raises high-noise recovery on fresh held-out seeds, 0.47 → 0.77 (IX.6). |\n| P8.10 | **Done** | Frozen confirmatory analysis (VII); Jev non-inferiority in development and on held-out fresh seeds (IX.5). |\n| P8.11 | **Done** (reduced) | Six-backbone repeatability (V.2), live H1 (V.3), topologies (IX.4), Jev (IX.5); held-out backbone comparison, Claude and Gemini vs gpt-6-luna on 16 episodes: non-inferior, at the ceiling (IX.7). |\n| P8.12 | Done | Formula scorer used for every run; fixtures in tests (I.4). |\n| P8.13 | **Done** | H1–H4 frozen before the held-out run (VII); Jev margin, gates, combination and test frozen in `jev_freeze_v1.json` before the Jev held-out run (IX.5). |\n| P8.14 | **Done** | VI.2; replay settings frozen and replicated on held-out windows (IX.8); labels reused for Jev (IX.5). |\n| P8.15 | **Done** (scoped) | Cohort-separated results with failures retained; language interface end-to-end and prevention out of scope by researcher decision (IX.8). |\n| P9.x | Open | This notebook and the report feed P9.5/P9.6. |'
R['limitations'] = R['limitations'].replace('Agent topologies (P8.6), direct LLM scheduling vs LLM-orchestrated optimisation (P8.7) and the language interface end-to-end\n  (P8.15) were not run.', 'The language interface end-to-end (P8.15) was not run. The topology (P8.6), direct-scheduling (P8.7) and Jev (H5)\n  studies of Part IX use one live model, one house and the clean condition, on development windows (Jev also on fresh held-out seeds); the Jev\n  comparisons sit at the recovery ceiling, so they can show no loss but not a small one.\n* **Strict comfort endpoint.** About half of the realistic-condition loss of `full` on the development onset cohort comes from\n  excursions of hundredths of a degree (IX.2); on fresh held-out seeds `full` loses about 8 points under the realistic condition, and the\n  comfort handler tested to close it improves comfort but not recovery (IX.2). Under high sensor noise the opt-in Kalman\n  filter + uncertainty margin raises recovery on fresh held-out seeds (0.47 → 0.77, IX.6); it was confirmed on the same 8 test windows\n  as earlier tests and is not part of the confirmatory family.')
assert 'IX.2' in R['limitations']
R['limitations'] += ("\n* **Ceiling and precision.** The Jev held-out test (H5) and the backbone comparison (IX.7) have every arm at or near"
    " full recovery, so they rule out a loss beyond the 5-point margin, not every small loss; the backbone subset is 14 of 16"
    " battery faults with 12 recoverable pairs. High-noise recovery of `full` varies strongly between held-out seed sets on the"
    " same windows (0.75, 0.58, 0.47), and the filter + margin gain (IX.6) was confirmed on one seed set."
    "\n* **Per-house SCM calibration.** The test houses' SCM settings were fitted on clean calibration windows only; under noise"
    " they name more causes but raise false alarms (IX.8).")

if __name__ == '__main__':
    print(len(R), 'readings')
print(len(R), 'readings')
