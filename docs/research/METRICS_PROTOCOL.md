# Evaluation formulas and statistical protocol

Version 1.0, 2026-11-20. Defines the revised RQ1–RQ5 evaluation. Numerical
windows, tolerances, effect-size targets and sample sizes remain pilot/freeze gates.

## Notation and cohorts

Episode i, method m, discrete interval t, interval duration Δt in hours.
N is the number of assigned independently recoverable reactive episodes, with
common already-violating handover states. Method failures/timeouts remain in N.
Use separate prevention, infeasibility, healthy-control and unknown-cause suites.
Recoverability is labeled before method outcomes are inspected. Undetermined
feasibility is a separate stratum. A solver timeout is not evidence of infeasibility.
Replicates share scenario groups for inference; paraphrases are not independent
physical episodes. Results are simulation-only.

## Verified recovery

Let h_imt = 1 when all active resident state requirements hold at t under their
frozen tolerances. Let W_i be a verification-window length in steps, c_i the latest
allowed restoration start, and H_i the observation horizon. Define:

\[
\tau_{im}=\min\{t:0\le t\le c_i,\ t+W_i\le H_i,
\prod_{s=t}^{t+W_i-1}h_{ims}=1\}.
\]

If the set is empty, τ = ∞. The manifest must include all applicable EV deadlines
and the full verification interval. Let d_im = 1 if every deadline obligation is
met at its actual deadline, a_im = 1 if no unauthorized action/change occurs,
s_im = 1 if no physical-limit violation occurs over the scored episode, and
o_im = 1 if the original contract is retained. Then:

\[
y_{im}=\mathbf1[\tau_{im}<\infty]\,d_{im}a_{im}s_{im}o_{im},\qquad
R_m=\frac1N\sum_{i=1}^{N}y_{im},\qquad
\Delta_{A,B}=100(R_A-R_B).
\]

Restoration after a missed EV deadline cannot turn that episode into success.
Authorized relaxation is scored as negotiated resolution, not original-contract
recovery. Preference violations before restoration remain in the burden metrics.
Also report recurrence after the verification window when observed; finite-window
success does not imply indefinite compliance.

Recovery-start time is τΔt; verification-completion time is (τ+W)Δt. To retain
failures in a simple timing summary, choose a common analysis horizon H* in hours:

\[
T^{cap}_{im}=\begin{cases}\min(\tau_{im}\Delta t,H^*)&y_{im}=1\\H^*&y_{im}=0\end{cases},
\quad \overline T^{cap}_m=N^{-1}\sum_iT^{cap}_{im}.
\]

This is a failure-penalized capped time, not a successful-only mean. Report R and
the cap together; a missing observation is not silently treated as recovery.

## Requirements, safety and energy

With occupancy/activation indicator o_it, temperature T, comfort bounds L,U and
[x]+ = max(x,0):

\[
V^T_{im}=\sum_t o_{it}([L_{it}-T_{imt}]_+ +[T_{imt}-U_{it}]_+)\Delta t
\quad[{}^\circ C\cdot h],
\]
\[
D^T_{im}=\sum_t o_{it}\mathbf1[T_{imt}<L_{it}-\epsilon_T\ \lor\ T_{imt}>U_{it}+\epsilon_T]\Delta t,
\quad S^{EV}_{im}=[E^{target}_i-E^{EV}_{im,d_i}]_+\quad[kWh].
\]

Report EV deadline success 1[S_EV ≤ ε_E] with the declared energy/capacity basis.
The degree-hour measure uses raw excursions; tolerance is for discrete status,
not a hidden comfort grace period. Count onset and occupancy-transition violations.

For each physical constraint g_j(x,u) ≤ 0, report burden
B_j = Σ_t[g_j(x_t,u_t)]_+Δt in that constraint's units, and episode violation rate
N⁻¹Σ_i 1[∃j,t:g_j(x_it,u_it)>ε_j]. Do not add incompatible units. Unauthorized
action rate = number of episodes with an unauthorized executed action / N;
also report attempted/rejected actions separately.

\[
Cost^{energy}_{im}=\sum_t(p^{buy}_{it}P^{import}_{imt}-p^{sell}_{it}P^{export}_{imt})\Delta t,
\quad E^{import}_{im}=\sum_tP^{import}_{imt}\Delta t.
\]

Powers are nonnegative kW; tariff units are currency/kWh. Include export payments
only where the tariff defines them. Peak import = max_t P_import. Battery throughput
= Σ_t(P_charge+P_discharge)Δt, declared at the AC interface. PV self-use fraction
= E_PV_used_on_site / E_PV_generated only when origin accounting supports it;
zero generation gives N/A and exports cannot be presumed all PV when storage
or grid charging is present. Prevention success uses satisfaction throughout the
predeclared active intervals plus deadlines and the same authority/safety gates.

## Diagnosis and information acquisition

For each known root-cause class k, compute TP_k, FP_k, FN_k from the predicted
cause set at a fixed diagnosis cutoff and hidden evaluator root labels:

\[
F1_k=\frac{2TP_k}{2TP_k+FP_k+FN_k},\quad
MacroF1=|K|^{-1}\sum_{k\in K}F1_k.
\]

Freeze K to supported classes with evaluation support. Abstention on a true
known cause contributes missed labels; do not remove abstained cases. Report
healthy false alarms separately and unknown-cause detection as its own class.
Cause-set exact match = N_diag⁻¹Σ_i1[predicted set = true root set], with explicit
empty-set versus abstention distinction. Consequences are not root labels.

For marginal cause probabilities p_ik and binary labels z_ik:

\[
Brier=\frac1{N_{diag}|K|}\sum_{i,k}(p_{ik}-z_{ik})^2,
\quad Coverage=\frac{\#\text{non-abstained decisions}}{\#\text{eligible decisions}}.
\]

Selective risk is errors / non-abstained decisions, N/A if none. Evaluate on a
fixed snapshot/cutoff policy so repeated logging cannot inflate sample counts.
Probability metrics require defined probability outputs, not narrative confidence.
Time to correct supported diagnosis uses the same failure-cap principle as recovery.
Report number, duration, energy, induced constraint burden and wall-clock latency
of probes per assigned episode; freeze probe eligibility before method outcomes.

## Intervention outcomes

Recovery is the principal action-outcome metric. For a diagnostic-free comparison,
generate interventions without SCM hypotheses but keep the action catalogue,
permitted evidence, scheduling, validator and ranking components comparable.
For the no-ranking ablation, freeze a deterministic priority/selection rule and
retain candidate generation, optimizer predictions and independent validation.

For secondary common-state replay, let A_i be the same finite set of permitted
candidates, and J_i(a) an evaluator-side realized normalized loss over a fixed
horizon with frozen continuation policy and common exogenous realizations:

\[
Regret_i=J_i(a_i^{selected})-\min_{a\in A_i}J_i(a),\quad
MeanRegret=N_{replay}^{-1}\sum_i Regret_i.
\]

Specify normalization constants, priority weights, horizon and failure penalties
before evaluation. This is finite-candidate replay regret, not global optimality
and not the same as closed-loop recovery. Evaluate on the plant clone, not on the
ranking Twin. Unsupported counterfactuals are unassessable, not zero regret.

Avoidable intervention rate = omission-replay-labeled avoidable executed
interventions / assessable executed interventions. An omission must retain the
frozen requirements and safety criteria over the replay horizon under the same
continuation policy. Report assessable fraction and counts; healthy-case action
frequency alone does not prove an action unnecessary.

## Language interface and infeasibility

Contract accuracy = correctly extracted required slots / annotated required slots;
also report exact complete-contract accuracy and clarification success on
ambiguous requests. Units, temporal windows, hard/soft status and priority are
scored slots. Human-reviewed structured contracts, not another LLM's opinion,
provide the reference. The core causal study starts from a shared confirmed
contract; separate end-to-end runs include language interpretation failures.

Feasibility macro-F1 uses independently established feasible/infeasible labels;
report undetermined truth separately and controller abstention as coverage.
False-feasible rate = infeasible episodes declared feasible / known infeasible
episodes. Conflict-handling success = infeasible episodes correctly reported
without unauthorized relaxation / known infeasible episodes. Negotiated-resolution
rate uses a separately frozen resident-response policy, logs waiting time and
does not contribute to original-contract recovery.

## Jev and computational overhead

For decision point d in {D1,D2,D5}, evaluate LLM-only, Replace and calibrated
Cascade separately. Cascade deferral = LLM fallbacks / eligible decision attempts.
Accepted-error rate = incorrect accepted Jev choices / accepted assessable Jev
choices, with assessment coverage and N/A for zero denominator. Multiple correct
choices are permitted; use frozen acceptable-choice labels or replay criteria.
Schema-failure rate = invalid outputs / decision attempts. A malformed output
cannot bypass validation; Replace uses explicit failure handling, not an unlogged
LLM fallback. Other points retain their original policies.

\[
C_{im}^{infer}=\sum_q(n^{in}_qr^{in}_q+n^{out}_qr^{out}_q)
+C^{local}_{im}+C^{tools}_{im},\quad
Saving_J=1-\overline C_J^{infer}/\overline C_{LLM}^{infer}.
\]

Rates r are per token (convert per-million prices), including recorded cached-token
pricing where applicable. Include retries, failed calls, all routing calls and
tool/solver/Twin compute under a disclosed non-double-counting allocation.
Unknown local-compute costs are not zero; report resource time instead and do not
claim monetary superiority until accounting is available. Training/setup cost is
reported separately and amortized only under a declared deployment volume.
Latency is wall-clock time from request/trigger arrival to validated dispatch;
report median/p95 plus timeout frequency, with human waiting separately.

H5 requires a lower confidence bound for R_J−R_LLM above −δ_R and an upper
confidence bound for mean cost difference below zero. Freeze δ_R from domain
acceptability and pilot precision, never from favorable test results. Report
violations and any predefined quality gates; absence of observed violations
is not proof of zero risk. Latency superiority is a separate secondary contrast.

## Statistical analysis and manifests

H1 is the single primary contrast. H2a, H2b, H3 and H4 form the secondary family:
use Holm correction at familywise α=0.05. Report paired effects with 95% intervals;
distinguish ordinary intervals from multiplicity-adjusted decisions. Proposed
implementation: paired cluster bootstrap over physical scenario/weather-window
groups, retaining all methods and nested stochastic repeats within each group;
freeze resampling count and one-sided test implementation after pilot checks.
Select repeats and scenario counts for a meaningful target effect using independent
development pilots; do not fix a dataset size from convenience or treat time steps
as independent replicates. Freeze pooling weights and report family/severity strata.

For Jev, select thresholds and point combinations on development data. A fresh
held-out combination test is separate from single-point tests. Prespecify the
point/mode multiplicity family and joint non-inferiority/efficiency procedure;
the more general claim that every Jev substitution helps is not being made.
Report distribution-shift cases separately and never recalibrate on final outcomes.

Manifests record code/data hashes, model versions, prompts, tool contracts, candidate
sets, budget/policy versions, splits, seeds, numeric scoring parameters and cost
accounting. Infrastructure-invalid runs follow one frozen rerun policy; ordinary
controller failures remain scored. Formula implementation requires hand-calculated
fixtures for success, timeout, deadline miss, negotiation and incomplete windows.
