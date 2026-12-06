# Article revisions: align "HEMS_Article_Methods_and_Experiments" with the implementation

Date: 2026-12-06. Source checked: the December 2026 draft PDF (14 pages) against the repository
at commit 7c50d2d (active workflow config `configs/simulation/causal_intervention_v3.json`).

**Why the article changes, not the code.** The confirmatory held-out test (protocol_freeze_v1)
and about 78,000 campaign runs were produced by the implemented method. Changing the planner or
ranking now would invalidate the frozen H1 result. The implemented design is also defensible on
its own terms (it plans with the same LSTM thermal model as the plant instead of a linearised one).

Each item gives the location, the text to find (quoted from the PDF) and the replacement.
Items 1–9 are corrections; items 10–14 are additions.

---

## Corrections

### 1. Section 2.1, step 4 (Generate and rank interventions)

**Find:**
> For each hypothesis in the posterior support, a mixed-integer linear program (MILP) produces the cost-minimising schedule that satisfies the hard requirements if that cause were true; a versioned Operational Twin rolls every candidate out under the diagnosed mechanisms, and candidates are ranked lexicographically by expected (or worst-case) outcome.

**Replace with:**
> Under the most probable (MAP) cause — or, in a variant, under every cause in the posterior support — a finite set of one-hour commands is predicted by the Twin, filtered by the safety checks, and four scheduling rules select candidate commands with a one-hot mixed-integer program (MILP); the Twin then scores every candidate under each hypothesis, weighted by the diagnosis belief, and candidates are ranked lexicographically by expected outcome (worst case when the diagnosis is uncertain, in the robust variant).

### 2. Section 2.2.5 (Cause-conditioned candidate generation and the MILP planner): replace the whole subsection

**Find:** the subsection from
> Candidates are generated either under the maximum-a-posteriori hypothesis (MAP) or under every hypothesis in the posterior support set — the smallest set covering 0.9 of the belief, at most three hypotheses.

through the end of the paragraph after Eq. (5), ending
> If no admissible schedule exists, the planner reports infeasibility explicitly instead of producing one.

**Replace with:**
> Candidates are generated under the maximum-a-posteriori (MAP) hypothesis in the default method, or, in the posterior-support variant, under every hypothesis in the smallest set covering 0.99 of the belief (at most three hypotheses). Each candidate is the command that would be right if its generating cause were true.
>
> Planning is receding and one hour long. For the generating hypothesis h, the planner builds a finite set of commands: HVAC levels u ∈ {−1, −0.5, −0.25, −0.1, 0, 0.1, 0.25, 0.5, 1} (negative = cooling) plus the levels at which the Twin's LSTM thermal prediction just reaches the lower edge, the centre and the upper edge of the comfort band (found by root search); battery commands b ∈ {−0.5, −0.25, 0, 0.25, 0.5}; and EV commands e ∈ {0, the minimum progress command, the command that finishes charging now}. Every combination is predicted by the Twin under h and kept only if it passes the same admission checks as the safety gate: model support, finite outputs, authority, EV connection, battery state-of-charge bounds, EV capacity, import limit, predicted comfort inside the band and EV energy at least the hour's progress floor.
>
> The progress floor follows the tariff look-ahead: the remaining EV energy is allocated to the cheapest published hours before the deadline under the diagnosed charger capacity (earliest hour first on ties), and the current hour must deliver its share. Stored battery energy is valued at the highest published price ahead times the battery's mean nominal conversion efficiency. The cost of an admissible command is
>
> c(a) = p_buy · I(a) − p_sell · X(a) − λ_B · (B_{t+1}(a) − B_t)   (2)
>
> where I and X are predicted grid import and export and λ_B is the battery value. Four scheduling rules then pick one command each from the admissible set with a one-hot MILP (HiGHS, 5 s time limit): economic (minimum c); battery reserve (maximum stored energy, then minimum c); early EV (maximum EV energy, then minimum c); comfort centre (minimum distance of the predicted temperature from the band centre, then minimum c). Secondary objectives are solved lexicographically, not weighted. Because heating and cooling share one signed HVAC command and the battery one signed command, simultaneous heating and cooling or charging and discharging cannot occur. If no command is admissible, the planner reports infeasibility explicitly and the validated fallback is used.

(Delete Eqs. 2–5 of the draft; the single cost equation above becomes Eq. 2. Renumber later equations.)

### 3. Section 2.2.6 (Twin rollouts and ranking)

**Find:**
> Every admissible candidate is rolled out in the Operational Twin under each hypothesis of the support set, with state synchronised to the current estimate. Duplicate candidates (identical commands) are merged. Candidates are ranked lexicographically by (i) posterior support of the hypotheses under which they meet the contract, (ii) expected EV shortfall, (iii) expected comfort degree-hours and (iv) expected cost. A robust variant ranks by the worst case over the support set instead of the expectation;

**Replace with:**
> Every candidate is predicted by the Operational Twin under each hypothesis of the catalogue, with state synchronised to the current estimate, and each outcome component is averaged with the diagnosis belief as weights. Candidates are ranked lexicographically by (i) expected unsupported outcome (the share of belief under which the Twin's prediction leaves its model support), (ii) expected EV shortfall against the hour's progress floor, (iii) expected comfort degree-hours and (iv) expected cost net of the battery value. Candidates with identical commands are merged before they are shown at D5 (the higher-ranked one is kept). A robust variant, used only when the diagnosis abstains or reports an unknown or confounded cause, ranks each component by its worst case over the whole catalogue instead of the belief-weighted expectation;

### 4. Section 2.2.8 (Independent validator, fallback and execution)

**Find:**
> A rejected or unavailable action is replaced by a validated deterministic fallback (comfort-first HVAC under the nominal model, EV charging while below target, battery idle).

**Replace with:**
> A rejected or unavailable action is replaced by a validated deterministic fallback (comfort-first HVAC under the currently diagnosed mechanisms, EV charging while below target, battery idle). The same rule under the nominal model is the evaluator-only prefix controller of the handover cohort (Section 4.1.4).

### 5. Section 2.2.1 (Plant, episodes and information boundary)

**Find:**
> An episode has 32 hourly transitions: hours 0–13 warm up the thermal model and hours 14–31 (18 h) are scored.

**Replace with:**
> An episode has 32 hourly transitions: hours 0–13 warm up the thermal model and hours 14–31 (18 h) are scored for comfort, EV service and cost; the recovery clock starts at the fault onset (onset cohort) or at the handover (handover cohort), see Section 2.2.10.

### 6. Section 2.2.10 (Verified recovery and outcome metrics)

**Find:**
> Let himt = 1 when all active requirements hold at hour t for episode i and method m, W the verification window (3 h), c the latest admissible restoration start and H the observation horizon (18 h).

**Replace with:**
> Let h_imt = 1 when all active requirements hold at hour t for episode i and method m, with t counted from the start of the recovery clock (the fault onset at hour 16 in the onset cohort; the handover at hour 19 in the handover cohort); W the verification window (3 h); H the observation horizon from that start to the end of the episode (16 h in the onset cohort, 13 h in the handover cohort); and c = H − W the latest admissible restoration start. An hour holds the comfort requirement only if the true indoor temperature stays inside the band (status tolerance ε_T = 0 °C).

### 7. Section 2.2.10, last sentence of the second paragraph

**Find:**
> LLM and decision-model cost is the per-episode sum of token-priced calls, including retries and failed calls, plus latency.

**Replace with:**
> LLM and decision-model cost is reported per episode as the number of calls, input and output tokens and provider latency, including retries and failed calls; token counts are converted to price only with the provider's published rates at the time of the run.

### 8. Section 2.2.7, after Table 2 (Jev Cascade calibration)

**Find:**
> and calibrated Jev Cascade, where the decision model's answer is accepted only above a confidence threshold calibrated on development data and the LLM is consulted otherwise.

**Replace with:**
> and calibrated Jev Cascade, where the decision model's answer is accepted only above a confidence threshold fitted on fit windows and confirmed on calibration windows, and the LLM is consulted otherwise.

### 9. Section 4.2, E12 (Decision delegation with Jev)

**Find:**
> LLM-only, Jev Replace and calibrated Jev Cascade are evaluated separately at D1, D2 and D5, with other points unchanged; Cascade thresholds are calibrated on development trajectories. A frozen selected combination is then tested on held-out episodes.

**Replace with:**
> Jev answers every decision of full-workflow episodes on the fit and calibration windows (reference house, six scenarios covering routine, error-recovery and ambiguous cases). Each answer is labelled by finite-candidate replay (Section E10): every outcome the workflow could dispatch at that hour — the deterministic fallback and each offered candidate — is replayed on the plant from the common state over 3 h with a frozen continuation, and a choice is correct if its outcome has zero lexicographic regret against the best replayed outcome (route choices at D1 and D2 are labelled through the workflow's routing, assuming a correct D5 choice). For each point, the Cascade threshold is the lowest confidence at which accepted answers number at least 30 with at most 10% error on fit traces, and it must meet the same limits on calibration traces; a point that fails receives no gate and always defers to the LLM. LLM-only, Jev Replace and Cascade are then compared on development episodes at D1, D2 and D5, with other points unchanged. The selected combination is frozen and tested once on fresh episodes — new seeds (2024, 2025) on the eight test windows of the reference house, which the confirmatory test (E13) had already used once; this reuse is disclosed.

---

## Additions

### 10. Section 1.3, new supplementary question (after S5)

**Add:**
> • S6 — direct LLM control versus LLM-orchestrated optimisation. Does the same language model recover better when it chooses among Twin-ranked, optimiser-generated candidates than when it chooses the HVAC, battery and EV commands itself from the same public information?

### 11. Section 4.2, Table 6: add a row

| # | Experiment | Arms compared | Cohort / condition | Answers |
|---|---|---|---|---|
| E14 | Direct LLM control | Direct LLM scheduling vs full workflow vs diagnosis-free, same live model | 40 handover episodes, clean | S6 |

### 12. Section 4.2, new experiment description after E13

**Add:**
> **E14 — Direct LLM control (S6)**
> *Purpose.* Separate the value of the optimiser and Twin from that of the language model.
> *Design.* In the direct arm the live model receives, each hour, the contract, the observed state, the published tariff, PV and load forecasts, the diagnosis and the Twin's predicted indoor temperature for seven HVAC levels, and returns normalised HVAC, battery and EV commands (or abstains). Its commands pass the same independent gate and fallback as every other method. The orchestrated and diagnosis-free arms are the live H1 replication runs of the same 40 episodes with the same model.
> *Endpoints.* Verified recovery on recoverable episodes (paired episode bootstrap), comfort degree-hours, EV shortfall, cost, fallback hours, calls, tokens and latency.

### 13. Section 4.3 (Statistical analysis), new bullet

**Add:**
> • Post-hoc sensitivity (disclosed). Verified recovery is re-scored with comfort status tolerances ε_T ∈ {0, 0.01, 0.05, 0.1, 0.2} °C, with recoverability re-labelled from the oracle witness at the same tolerance. The frozen ε_T = 0 result remains the confirmatory one.

### 14. Section 4.2, E11 (Live-LLM validation), last paragraph

**Find:**
> Centralised, hierarchical and decentralised agent topologies, and D2 routing, are run live in the home loop.

**Replace with:**
> Centralised, hierarchical and decentralised agent topologies, and D2 routing, are run live in the home loop on the same 40 handover episodes as the live H1 replication, with both arms (full and diagnosis-free) under each topology.

---

## Notes (no change needed)

- Section 2.2.7, Table 2, D2: the article's wording ("replanning continues only on a supported diagnosis") matches the code. The prompt text shown to the model additionally mentions "confirms a healthy home"; that wording is in the frozen workflow prompt and is left as is.
- Section 2.2.3 describes the Operational Twin as versioned with approval-gated parameter promotion. This was not checked against the code in this review.
- If the noise-aware comfort handler is adopted later, it needs its own subsection in 2.2 and a development and fresh-seed evaluation entry; it is not part of the frozen method.
