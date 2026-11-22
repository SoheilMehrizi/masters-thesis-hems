# Research implementation backlog

Updated: 2026-11-22

Track completion by changing `- [ ]` to `- [x]`. Complete work task by task, following the researcher's instructions. This checklist records the full research scope; it does not authorize implementation or finalize unresolved methodological choices.

Checked items have saved verification evidence. Unchecked items are pending or not yet verified as complete; some may already have partial work. Architectural agreement alone does not count as implementation completion. Paper-derived baselines remain candidates until their scope and feasibility are agreed.

## Current position and next task

P1.1–P1.3 are complete according to [saved setup validation](../../reports/setup/setup_validation.md) and [implementation notes](../../reports/setup/implementation_notes.md). These checks were not rerun when this backlog was created. The P1 simulator milestone is complete for the validated scenarios and documented scope.

**P0 design is complete**, confirmed by the researcher on 2026-11-16. **Next task: P2.2 — implement and validate preference-drift scenarios.** Numeric experiment manifests and implementation validation gates remain mandatory.

P0.1 is complete following researcher confirmation of the [versioned research specification](../research/RESEARCH_SPECIFICATION.md). Confirmed: causal diagnosis/corrective intervention is central; Jev is optional; the first study uses one home with HVAC, EV charging, PV, stationary battery and fixed loads. LLMs interpret, diagnose using an explicit Dynamic SCM, and select interventions; a constrained optimizer computes schedules with independent validation. Use a frozen Reference Twin and versioned Operational Twin. Default to electricity-cost minimization unless explicitly confirmed resident priorities override it. Validated HVAC/EV rescheduling is automatic within unchanged requirements. The selected title, natural-language input, occupied-home 22.5–23.5°C example band, EV clarification and infeasibility negotiation are recorded. The companion P0.2–P0.5 designs are also complete; exact numerical settings and executable components remain subject to their recorded validation gates.

The [interactive literature library](../site/literature/index.html) now contains analyses of all 29 unique local articles, including six Jev decision-model studies and their [roles in our research and baseline recommendations](../site/literature/research-map.html). This literature deliverable supports P0; it does not finalize specification choices or mark P0 tasks complete.

**Next task: P2.2 — implement and validate preference-drift scenarios.**

P1.4 completed on 2026-11-21: original annual sizing reproduced with 22/22 exact comparisons and 9/9 seasonal/reset rating checks. See [sizing validation](../../reports/setup/annual_sizing_validation.md). P1.5 completed on 2026-11-21: 11/11 checks passed, covering all annual input rows and nine simulator policy/window runs. See [EV/tariff validation](../../reports/setup/ev_tariff_validation.md). Dataset-label boundaries are verified; civil-clock mapping and full-year closed-loop feasibility are not claimed.

P1.6 completed on 2026-11-21: [episode contract validation](../../reports/setup/episode_contract_validation.md), 12/12 cases, 24 episodes and 840 transitions. First LSTM prediction is at local step 13; HVAC action control begins at 14. All exposed channels mapped, reset replay exact, and no observation-bound violations in the tested windows.

## Research revision agreed on 2026-11-20

The researcher approved separate D1 (workflow routing), D2 (diagnostic-tool choice)
and D5 (intervention choice) studies using LLM-only, Jev Replace and calibrated
Jev Cascade, followed by a frozen selected combination on held-out episodes.
D3/D4/D6 remain unchanged in the initial Jev study. This follows the working core.
The current RQ1–RQ5 numbering supersedes the earlier H2–H4 mapping; single-action
and topology studies remain supplementary. No implementation task is completed
by this scope revision, and the next simulator task remains P1.4.

Design artifacts: [English proposal sections](../proposals/RESEARCH_REVISIONS_EN.md),
[formula protocol](../research/METRICS_PROTOCOL.md),
[benchmark design and source audit](../research/BENCHMARK_DESIGN.md),
[architecture](../research/ARCHITECTURE_REVIEW.md), and
[platform requirements](../research/PLATFORM_SPECIFICATION.md).

## Completion rule

Before checking an implementation task, its scoped behavior must work, relevant checks must pass, and an evidence link must be recorded. For design tasks, record the agreed specification and remaining assumptions. For experiments, retain configuration, seeds, results, and limitations. Mark deferrals explicitly instead of checking them as completed.

## P0 — Research specification

- [x] P0.1 Consolidate agreed research decisions and unresolved choices in a versioned specification.
- [x] P0.2 Formalize all five degradation families, including simultaneous and cascading causes.
- [x] P0.3 Define observed, latent, and evaluator-only variables and access boundaries.
- [x] P0.4 Define component interfaces, data contracts, units, and time semantics.
- [x] P0.5 Define hypotheses, metrics, and model/experiment versioning.

P0.5 completed design decisions P05-D001–D010: verified recovery success rate as primary; four core methods, four ablations and two adapted diagnostic baselines; hierarchical core with supplementary topology studies; separated development/held-out evaluation; separate reactive/prevention suites; paired effects with 95% intervals and pilot-based repeats; frozen manifests and complete run/approval logs. Completion evidence: [agreed evaluation specification v1.0](../research/EVALUATION_SPECIFICATION.md) and final researcher confirmation P05-D010. Endpoint formulas and directional hypotheses are agreed; numeric protocol, statistical implementation and baseline fidelity remain required before evaluation.

P0.4 completed design decisions P04-D001–D010: automatic validated battery scheduling within unchanged limits; automatic isolated Operational Twin candidate fitting/testing with approval before active promotion initially; active probes only under an explicitly approved bounded policy; receding-horizon/event-triggered execution; validated deterministic fallback with explicit failure reporting; bounded conditional multi-step plans; linear/piecewise-linear LP/MILP scheduling; immediate scoring of active-band violations without implicit grace; deterministic monitoring with event-triggered LLM diagnosis. Completion evidence: [agreed component contracts v1.0](../research/COMPONENT_CONTRACTS.md) and researcher consolidated confirmation (P04-D010). Executable schemas, audited clock/channel mapping and numerical settings remain later validation gates.

P0.3 completed design decisions P03-D001–D008 are recorded in the [agreed information access policy](../research/INFORMATION_ACCESS_SPECIFICATION.md): evaluator-only hidden truth/future realizations; validated measurement categories; exact observations followed by selected robustness tests; shared timestamped evidence with role-specific views; observation/history-based Twin state estimation; competing hypotheses, unknown outcomes and abstention. Declared future plans with clarification and bounded recent history plus logged bounded retrieval are confirmed. Completion evidence: linked v1.0 policy and researcher answers. Channel mappings, leakage checks and pilot-selected numeric budgets remain mandatory validation gates. P0.5 is also complete; next implementation task is P1.4.

Deliverable: agreed research specification and architecture contracts. Existing conceptual decisions are inputs to this work, not decisions to reopen automatically.

P0.1 completion evidence: [research specification v1.0](../research/RESEARCH_SPECIFICATION.md), D001–D017; researcher confirmed scope, question and recovery definition on 2026-11-16. Companion P0.2–P0.5 designs are now agreed; remaining realization details are explicitly gated. Agreed design: [P0.2 degradation scenarios](../research/DEGRADATION_SPECIFICATION.md).

P0.2 completed design decisions P02-D001–D012: use explicit confirmed preference updates; cover HVAC capacity, EV charging-power, battery discharge-power and PV-output derating plus battery energy-capacity and efficiency losses initially. Progress from healthy/isolated scenarios to selected simultaneous/cascading cases; begin with abrupt persistent changes, then selected gradual/temporary cases. Include recoverable and infeasible cases with matched controls. Forecasts cover PV, outdoor temperature and fixed loads; model mismatch covers thermal response and battery efficiency; coordination covers delayed/missing delivery and stale versions with validation enabled. Battery accounting and selected combinations are confirmed in the linked v1.0 design. Numeric severities and timing require independent pilots and a frozen P2 manifest before evaluation (P02-D012). P0.2 completion records design agreement, not implementation. Access policy: [P0.3](../research/INFORMATION_ACCESS_SPECIFICATION.md), also complete.

## P1 — CityLearn simulator reproduction

- [x] P1.1 Pin and verify CityLearn 3.2.0 and the audited source commit.
- [x] P1.2 Recover and audit the Custom Alameda artifacts; verify all 29 recorded payload hashes.
- [x] P1.3 Load and verify the selected building, schema, and LSTM dynamics.
- [x] P1.4 Reproduce and verify fixed annual equipment sizing.
- [x] P1.5 Verify synthetic EV schedules and time-of-use tariffs, including departure-target feasibility and interval boundaries.
- [x] P1.6 Validate observations, actions, resets, and LSTM warm-up across intended episode windows.
- [x] P1.7 Reproduce the winter and summer thermal-response reference experiments.
- [x] P1.8 Validate EV, battery, PV, and energy-balance behavior.
- [x] P1.9 Validate determinism, logging, and KPI interpretation across the benchmark.

Evidence for P1.1–P1.3: [setup validation](../../reports/setup/setup_validation.md). The existing 48-transition winter smoke test does not complete P1.7. Synthetic inputs and unverified forecast issue times/calendar timezone must remain explicitly documented.

Deliverable: reproducible, validated simulation foundation.

## P2 — Degradation-injection benchmark

- [x] P2.1 Define and validate healthy reference scenarios.
- [ ] P2.2 Implement and validate preference-drift scenarios.
- [ ] P2.3 Implement and validate forecast-error scenarios without future-data leakage.
- [ ] P2.4 Implement and validate Digital Twin model-mismatch scenarios.
- [ ] P2.5 Implement and validate equipment-degradation scenarios.
- [ ] P2.6 Implement and validate scheduling/coordination-failure scenarios.
- [ ] P2.7 Implement simultaneous and cascading degradation scenarios.
- [ ] P2.8 Define and enforce limited-observability conditions.
- [ ] P2.9 Isolate hidden ground truth and establish paired counterfactual evaluation.
- [ ] P2.10 Complete benchmark artifact/license and novelty-overlap audit, including HomeBench, preference-to-constraint data, PersonalHomeBench, SmartBench, Trail/Trek, LBNL FDD and energy-scheduling resources; retain a versioned coverage matrix.
- [ ] P2.11 Implement executable episode/input, private evaluator and run-result schemas; use request_feasibility with feasible/infeasible/undetermined evidence and separate recovery_eligibility; keep selected interventions and plans as run outputs.
- [ ] P2.12 Build seeded, stratified scenario sampling and English request generation from structured contracts; human-check semantics and ambiguity, retain annotation disagreement and rejected-generation reasons.
- [ ] P2.13 Establish independent feasibility/recoverability witnesses and conditional certificates; replay witness plans, retain undetermined cases and freeze common reactive/prevention cohorts before controller outcomes.
- [ ] P2.14 Enforce grouped fitting/calibration/development/test splits across physical windows, seeds and all paraphrases; audit future/history leakage and reserve selected combinations/severities for generalization.
- [ ] P2.15 Package benchmark generator, data card, provenance/licenses, hashes, scorer and baseline evidence; require reproducible replay and multiple-valid-plan scoring before claiming a dataset contribution.

Deliverable: versioned benchmark with documented onset times, severities, mechanisms, and information boundaries.

## P3 — Controllers and baseline reproduction

- [ ] P3.1 Implement a rule-based HEMS baseline.
- [ ] P3.2 Agree and implement an MPC/MILP formulation.
- [ ] P3.3 Implement constrained direct LLM scheduling.
- [ ] P3.4 Resolve scope and implement the selected LA-UPAHEM comparison, documenting adaptations.
- [ ] P3.5 Resolve scope and implement the selected El Makroum agentic scheduling comparison.
- [ ] P3.6 Evaluate healthy-operation performance under matched conditions.
- [ ] P3.7 Document baseline fidelity, budgets, shared tasks, and reproduction limitations.

Deliverable: comparable controller interfaces and reproducible reference results. DRL remains a possible comparison, not the proposed core controller.

## P4 — Digital Twin infrastructure

- [ ] P4.1 Implement the Reference Twin with frozen reference parameters.
- [ ] P4.2 Implement the versioned Operational Twin.
- [ ] P4.3 Implement state/history synchronization using permitted evidence.
- [ ] P4.4 Generate evidence and residuals with provenance.
- [ ] P4.5 Implement isolated hypothetical rollouts from consistent snapshots.
- [ ] P4.6 Implement calibration authorization, validation, and rollback.
- [ ] P4.7 Test separation of equipment degradation, model mismatch, and evaluator state.

Deliverable: isolated, versioned dual-Twin subsystem.

## P5 — Dynamic SCM and diagnosis

- [ ] P5.1 Specify the time-indexed hierarchical causal graph.
- [ ] P5.2 Specify structural mechanisms, hidden states, and causal assumptions.
- [ ] P5.3 Agree and implement the probabilistic inference representation.
- [ ] P5.4 Define evidence likelihoods, priors, and calibration procedure.
- [ ] P5.5 Implement dependent, simultaneous-cause belief inference.
- [ ] P5.6 Implement unknown-cause and abstention behavior with justified thresholds.
- [ ] P5.7 Evaluate identifiability and confounded cause pairs.
- [ ] P5.8 Implement the agreed diagnostic baselines.
- [ ] P5.9 Evaluate selective safe tests using decision value, cost, and risk.
- [ ] P5.10 Validate causal/interventional predictions and uncertainty calibration.
- [ ] P5.11 Version a physics-informed causal graph with mechanisms, units, time lags, observed/latent variables and uncertainty; validate supported interventional edges and expose graph metadata to the dashboard.

Deliverable: probabilistic causal diagnosis engine with a structured diagnosis-to-planner contract.

## P6 — Intervention planning and execution

- [ ] P6.1 Define the typed operation library, preconditions, permissions, and side effects.
- [ ] P6.2 Define conditional multi-step plan schemas and termination rules.
- [ ] P6.3 Implement structural plan validation.
- [ ] P6.4 Implement deterministic safety and authority checks, including fallback constraints.
- [ ] P6.5 Evaluate candidate plans using Twin rollouts and causal hypotheses.
- [ ] P6.6 Agree and implement expected-loss and robust-loss planning objectives.
- [ ] P6.7 Implement bounded active diagnostic probes and independent safety checks.
- [ ] P6.8 Implement staged execution, delivery uncertainty, idempotency, outcome verification, and replanning.
- [ ] P6.9 Implement agreed intervention baselines and component ablations.

Deliverable: safe intervention workflow covering structural, safety, sandbox, and runtime validation gates.

## P7 — Agentic architectures and research platform

- [ ] P7.1 Define shared prompts, tool permissions, model configuration, and contracts.
- [ ] P7.2 Implement the centralized architecture.
- [ ] P7.3 Implement the hierarchical architecture.
- [ ] P7.4 Implement the decentralized architecture with disagreement and timeout handling.
- [ ] P7.5 Integrate common SCM and Twin interfaces across architectures.
- [ ] P7.6 Test failure handling, fallback, and authority boundaries.
- [ ] P7.7 Instrument matched computational budgets, tokens, latency, and cost.
- [ ] P7.8 Implement typed D1/D2/D5 strategy adapters for LLM-only, Jev Replace and Cascade; record candidate sets, invalid outputs, abstention and fallback without bypassing validation.
- [ ] P7.9 Collect development decision traces including error-recovery states; calibrate gates separately by point, freeze thresholds and audit training/test isolation before Jev evaluation.
- [ ] P7.10 Establish FastAPI domain services, repository interfaces and PostgreSQL migrations; test runtime/evaluator access separation and immutable manifests.
- [ ] P7.11 Implement LangGraph workflow state, checkpoints, bounded loops and approval pauses with LangChain model/tool adapters; verify retry/idempotency and worker restart behavior.
- [ ] P7.12 Dockerize React, API, experiment worker and PostgreSQL with health checks, persistent volumes, dependency pins and backend secret injection; validate clean startup and documented reproduction.
- [ ] P7.13 Build the React English/Persian shell with RTL, accessible controls, unit/time formatting and responsive layouts; verify both language journeys.
- [ ] P7.14 Build graphical house/Twin state and weather/device/power charts; distinguish observations, estimates and predictions with timestamps and missing-data states.
- [ ] P7.15 Build the interactive architecture and causal-graph views; expose D1/D2/D5 choices, supported ablations and edge mechanisms; reject incompatible variants in backend.
- [ ] P7.16 Build the preference/confirmation interface and clickable workflow trace with step inputs, outputs, evidence, errors and verification; automatically execute only validated plans.
- [ ] P7.17 Connect dashboard execution to CityLearn through backend adapters; show aligned Twin predictions versus plant outcomes and detailed success/failure reasons; test state isolation and clock/sign/unit mappings.
- [ ] P7.18 Build the experiment laboratory for method/scenario selection and all manifest parameters, queued jobs, stop/resume and configuration export; persist immutable run configurations.
- [ ] P7.19 Build comparison filters and charts for all supported baselines/ablations using backend metrics, paired intervals, cohort denominators and failed-run visibility.
- [ ] P7.20 Build backend LLM/Jev connection settings and schema checks with secret redaction, model/threshold versioning and timeout/fallback controls.
- [ ] P7.21 Evaluate whether Redis queues/cache or pgvector retrieval are needed; document the decision, version cache keys and use Chroma only with a justified alternative design.
- [ ] P7.22 Verify the complete bilingual request-to-plan-to-simulator-to-metrics journey, replay traces, worker recovery, invalid configuration handling and hidden-truth isolation.

Deliverable: hierarchical core first, supplementary comparable topologies, and a bilingual containerized research platform. See [platform acceptance criteria](../research/PLATFORM_SPECIFICATION.md). P7.10–P7.13 establish platform foundations; P7.14–P7.20 depend on relevant P1–P6 service contracts and validated capabilities. P7.8–P7.9 precede Jev experiments after the core works. No frontend scientific computation. Mock displays must be labeled until connected to real backend runs.

## P8 — Experiments

- [ ] P8.1 Freeze scenario definitions, seeds, train/validation/test splits, and evaluation protocol.
- [ ] P8.2 Evaluate diagnostic performance, uncertainty calibration, and abstention.
- [ ] P8.3 Evaluate single, simultaneous, and cascading causes.
- [ ] P8.4 Compare passive diagnosis with selective active diagnosis.
- [ ] P8.5 Measure observed recovery, safety, cost, comfort, and unnecessary interventions.
- [ ] P8.6 Compare the three agent topologies under matched conditions.
- [ ] P8.7 Compare direct LLM scheduling and LLM-orchestrated optimization.
- [ ] P8.8 Run agreed ablations that test the contribution claims.
- [ ] P8.9 Run robustness, model-mismatch, missing-data, and out-of-distribution tests.
- [ ] P8.10 Complete statistical analysis, confidence intervals, and failure/negative-result analysis.
- [ ] P8.11 Compare fixed-workflow LLM backbones and selected Jev D1/D2/D5 substitutions; test each Replace/Cascade condition separately and a development-selected combination on fresh held-out episodes.
- [ ] P8.12 Implement the formula-based scorer with hand-calculated fixtures for recovery, deadline misses, failures, negotiation, safety violations, empty denominators and incomplete verification windows.
- [ ] P8.13 Freeze RQ1–RQ5 contrasts, Jev non-inferiority margin, inference-cost accounting, paired cluster inference, multiplicity families and pilot-based sample size before final evaluation.
- [ ] P8.14 Validate common-state finite-candidate intervention replay and omission-based avoidability labels; freeze continuation policies, outcome normalization and assessability reporting.
- [ ] P8.15 Produce separate end-to-end language-interface, reactive recovery, prevention, infeasibility, healthy-control and unknown-cause results with all assigned controller failures retained.

P05-D011 clarification (2026-11-17): compare Gemini/GPT/Qwen-family candidates with exact versions selected later. Preserve architecture, memory policy and initial evidence, tools and output schemas. Closed-loop generated memories and trajectories may differ; use separate fixed-evidence replay to compare identical decision inputs. The 2026-11-20 decision selects D1/D2/D5 and LLM-only/Replace/Cascade; freeze exact models, thresholds and budgets later. Jev experiments follow the working core. See the [controlled comparison protocol](../research/EVALUATION_SPECIFICATION.md#controlled-model-and-module-comparisons).

Deliverable: reproducible experimental evidence. Freeze the protocol before final evaluation; do not tune on the test set.

## P9 — Paper and reproducibility release

- [ ] P9.1 Verify primary literature and complete the novelty-collision audit.
- [ ] P9.2 Finalize precise, evidence-supported contribution statements.
- [ ] P9.3 Document simulator, dataset, model, and synthetic-extension provenance.
- [ ] P9.4 Write the mathematical methodology and explicit assumptions.
- [ ] P9.5 Report baselines, adaptations, experimental results, and computational costs.
- [ ] P9.6 Document threats to validity and simulation-only limitations.
- [ ] P9.7 Prepare and verify the reproducibility repository and execution instructions.
- [ ] P9.8 Prepare the manuscript and submission package for the agreed venue.

Deliverable: reviewable publication and reproducibility package. Submission/publication is a separate instructed action.

## Milestone checklist

- [x] M1 — Complete simulation foundation verified (P1).
- [ ] M2 — Degradation benchmark validated (P2).
- [ ] M3 — Control baselines established (P3).
- [ ] M4 — Twins and causal diagnosis validated (P4–P5).
- [ ] M5 — Safe intervention workflow operational (P6).
- [ ] M6 — Agent architectures implemented and compared (P7 and P8.6).
- [ ] M7 — Experimental results finalized (P8).
- [ ] M8 — Publication and reproducibility package ready (P9).

## Evidence and decision log

Add a row whenever a task is completed, deferred, blocked, or materially re-scoped. Preserve task IDs when refining the plan.

| Task | Status | Evidence / decision | Recorded date |
|---|---|---|---|
| P0.5 / P2 / P7 / P8 / P9 | Design revision | 2026-11-20 researcher agreement: selected Jev points/modes, revised English research sections, formula protocol, benchmark construction and bilingual platform scope; implementation remains pending | 2026-11-20 |
| P2.1 | Complete | [Healthy reference fixtures](../../reports/setup/healthy_reference_validation.md): two nominal seasonal cases, exact replay and 288 validated transitions | 2026-11-22 |
| P1.9 | Complete | [Replay, logs and KPI audit](../../reports/setup/run_kpi_validation.md): six cases, 18 runs, 864 transitions and terminal observation caveat | 2026-11-22 |
| P1.8 | Complete | [Nominal device and AC-bus audit](../../reports/setup/energy_balance_validation.md): six cases, 432 transitions; bounded nominal scope and exclusions recorded | 2026-11-22 |
| P1.7 | Complete | [Seasonal reproduction](../../reports/setup/seasonal_response_validation.md): both retained maxima exact; 10/10 checks, six runs | 2026-11-22 |
| P1.6 | Complete | [Episode contract audit](../../reports/setup/episode_contract_validation.md): both scenarios, three seasonal windows plus three warm-up boundary windows; 12/12 cases | 2026-11-21 |
| P1.5 | Complete | [Annual input audit and sampled charging witnesses](../../reports/setup/ev_tariff_validation.md): 11/11 checks; 18/18 charging-policy departures met, 0/9 zero-charge controls met; timing/forecast limitations recorded | 2026-11-21 |
| P1.4 | Complete | [Annual sizing reproduction and frozen-window checks](../../reports/setup/annual_sizing_validation.md); isolated PySAM dependency approved | 2026-11-21 |
| P1.1 | Complete | [Saved validation](../../reports/setup/setup_validation.md): version and source provenance | 2026-11-13 |
| P1.2 | Complete | [Saved validation](../../reports/setup/setup_validation.md): recovered payload integrity | 2026-11-13 |
| P1.3 | Complete | [Saved validation](../../reports/setup/setup_validation.md): model, initialization, rollout, replay, thermal response | 2026-11-13 |

Dates above record backlog reconciliation, not new test execution dates. The initial-paper subset, final venue, detailed inference method, loss weights, thresholds, and experiment counts remain open until agreed.
