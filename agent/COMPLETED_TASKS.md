# Completed thesis tasks and supporting evidence

Snapshot dated 2026-11-25. All 82 checked task IDs from the [canonical backlog](../docs/planning/PROJECT_BACKLOG.md) appear below. The phase and status describe the verified scope. See the [project handoff](PROJECT_HANDOFF.md) for the current results and open validation.

## P0 Research design

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P0.1 | Consolidate agreed research decisions and unresolved choices in a versioned specification | Design agreed | [Agreed specification](../docs/research/RESEARCH_SPECIFICATION.md) |
| P0.2 | Formalize all five degradation families, including simultaneous and cascading causes | Design agreed | [Agreed specification](../docs/research/DEGRADATION_SPECIFICATION.md) |
| P0.3 | Define observed, latent, and evaluator-only variables and access boundaries | Design agreed | [Agreed specification](../docs/research/INFORMATION_ACCESS_SPECIFICATION.md) |
| P0.4 | Define component interfaces, data contracts, units, and time semantics | Design agreed | [Agreed specification](../docs/research/COMPONENT_CONTRACTS.md) |
| P0.5 | Define hypotheses, metrics, and model/experiment versioning | Design agreed | [Agreed specification](../docs/research/EVALUATION_SPECIFICATION.md) |

## P1 Simulator foundation

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P1.1 | Pin and verify CityLearn 3.2.0 and the audited source commit | Verified scope | [Saved validation](../reports/setup/setup_validation.md) |
| P1.2 | Recover and audit the Custom Alameda artifacts; verify all 29 recorded payload hashes | Verified scope | [Saved validation](../reports/setup/setup_validation.md) |
| P1.3 | Load and verify the selected building, schema, and LSTM dynamics | Verified scope | [Saved validation](../reports/setup/setup_validation.md) |
| P1.4 | Reproduce and verify fixed annual equipment sizing | Verified scope | [Annual sizing reproduction and frozen-window checks](../reports/setup/annual_sizing_validation.md) |
| P1.5 | Verify synthetic EV schedules and time-of-use tariffs, including departure-target feasibility and interval boundaries | Verified scope | [Annual input audit and sampled charging witnesses](../reports/setup/ev_tariff_validation.md) |
| P1.6 | Validate observations, actions, resets, and LSTM warm-up across intended episode windows | Verified scope | [Episode contract audit](../reports/setup/episode_contract_validation.md) |
| P1.7 | Reproduce the winter and summer thermal-response reference experiments | Verified scope | [Seasonal reproduction](../reports/setup/seasonal_response_validation.md) |
| P1.8 | Validate EV, battery, PV, and energy-balance behavior | Verified scope | [Nominal device and AC-bus audit](../reports/setup/energy_balance_validation.md) |
| P1.9 | Validate determinism, logging, and KPI interpretation across the benchmark | Verified scope | [Replay, logs and KPI audit](../reports/setup/run_kpi_validation.md) |

## P2 Development benchmark

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P2.1 | Define and validate healthy reference scenarios | Verified scope | [Healthy reference fixtures](../reports/setup/healthy_reference_validation.md) |
| P2.2 | Implement and validate preference-drift scenarios | Verified scope | [Confirmed preference update fixtures](../reports/setup/preference_drift_validation.md) |
| P2.3 | Implement and validate forecast-error scenarios without future-data leakage | Verified scope | [Causal forecast fixtures](../reports/setup/forecast_error_validation.md) |
| P2.4 | Implement and validate Digital Twin model-mismatch scenarios | Verified scope | [Isolated predictive mismatch cases](../reports/setup/degradation_validation.json) |
| P2.5 | Implement and validate equipment-degradation scenarios | Verified scope | [Abrupt equipment variants](../reports/setup/degradation_validation.json) |
| P2.6 | Implement and validate scheduling/coordination-failure scenarios | Verified scope | [Plan delivery audit](../reports/setup/plan_delivery_validation.json) |
| P2.7 | Implement simultaneous and cascading degradation scenarios | Verified scope | [Simultaneous results](../reports/setup/combined_degradation_validation.json) · [bounded cascade pilot](../reports/setup/cascade_validation.json) |
| P2.8 | Define and enforce limited-observability conditions | Verified scope | [Controller view checks](../reports/setup/controller_view_validation.json) |
| P2.9 | Isolate hidden ground truth and establish paired counterfactual evaluation | Verified scope | [Paired fixture and public-only worker validation](../reports/setup/benchmark_record_validation.json) |
| P2.10 | Complete benchmark artifact/license and novelty-overlap audit, including HomeBench, preference-to-constraint data, PersonalHomeBench, SmartBench, Trail/Trek, LBNL FDD and energy-scheduling resources; retain a versioned coverage matrix | Verified scope | [Source audit v1.1](../docs/research/BENCHMARK_SOURCE_AUDIT_V1.md) |
| P2.11 | Implement executable episode/input, private evaluator and run-result schemas; use request_feasibility with feasible/infeasible/undetermined evidence and separate recovery_eligibility; keep selected interventions and plans as run outputs | Verified scope | [Executable development records](../reports/setup/benchmark_record_validation.json) |
| P2.12 | Build seeded, stratified scenario sampling and English request generation from structured contracts; human-check semantics and ambiguity, retain annotation disagreement and rejected-generation reasons | Verified scope | [Six researcher-approved English interpretations](../reports/setup/request_review.md) |
| P2.13 | Establish independent feasibility/recoverability witnesses and conditional certificates; replay witness plans, retain undetermined cases and freeze common reactive/prevention cohorts before controller outcomes | Verified scope | [Matched reactive and prevention witnesses](../reports/setup/cohort_witness_validation.md) |
| P2.14 | Enforce grouped fitting/calibration/development/test splits across physical windows, seeds and all paraphrases; audit future/history leakage and reserve selected combinations/severities for generalization | Verified scope | [Researcher-approved grouped split and reserved recipe](../reports/setup/benchmark_split_review.md) |
| P2.15 | Package benchmark generator, data card, provenance/licenses, hashes, scorer and baseline evidence; require reproducible replay and multiple-valid-plan scoring before claiming a dataset contribution | Verified scope | [Verified local package](../reports/setup/benchmark_package_validation.md) |

## P3 Controller baselines

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P3.1 | Implement a rule-based HEMS baseline | Verified scope | [Rule-based HEMS validation](../reports/setup/rule_based_validation.md) |
| P3.2 | Agree and implement an MPC/MILP formulation | Development | [Approved MILP and implementation](../docs/research/MPC_MILP_FORMULATION.md) · [Calibration audit](../reports/setup/mpc_thermal_calibration.json) |
| P3.3 | Implement constrained direct LLM scheduling | Development | [Direct scheduler and endpoint setup](../docs/research/DIRECT_LLM_SCHEDULING.md) · [Offline checks](../reports/setup/direct_llm_development_validation.json) · [live GapGPT smoke test](../reports/setup/direct_llm_live_smoke.json) · [Accepted joint HVAC and EV live smoke](../reports/setup/direct_llm_live_hvac_ev_smoke.json) |
| P3.4 | Resolve scope and implement the selected LA-UPAHEM comparison, documenting adaptations | Development | [Approved supplementary HVAC and battery scope](../docs/research/LA_UPAHEM_ADAPTATION.md) |
| P3.5 | Resolve scope and implement the selected El Makroum agentic scheduling comparison | Development | [Approved supplementary EV-only scope](../docs/research/EL_MAKROUM_ADAPTATION.md) · [validated agentic scheduling pilot](../reports/setup/makroum_development_validation.json) |
| P3.6 | Evaluate healthy-operation performance under matched conditions | Development | [Matched healthy-operation evaluation](../reports/setup/healthy_baseline_evaluation.md) |
| P3.7 | Document baseline fidelity, budgets, shared tasks, and reproduction limitations | Verified scope | [Baseline fidelity, budgets and reproduction register](../docs/research/BASELINE_FIDELITY.md) |

## P4 Digital Twins

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P4.1 | Implement the Reference Twin with frozen reference parameters | Verified scope | [Frozen Reference Twin](../reports/setup/reference_twin_validation.md) |
| P4.2 | Implement the versioned Operational Twin | Verified scope | [Versioned Operational Twin](../reports/setup/operational_twin_validation.md) |
| P4.3 | Implement state/history synchronization using permitted evidence | Verified scope | [Twin synchronization](../reports/setup/twin_synchronization_validation.md) |
| P4.4 | Generate evidence and residuals with provenance | Verified scope | [Prediction provenance and signed residuals](../reports/setup/twin_residual_validation.md) |
| P4.5 | Implement isolated hypothetical rollouts from consistent snapshots | Verified scope | [Isolated hypothetical rollouts](../reports/setup/twin_rollout_validation.md) |
| P4.6 | Implement calibration authorization, validation, and rollback | Development | [Calibration and authorization lifecycle](../reports/setup/twin_calibration_validation.md) |
| P4.7 | Test separation of equipment degradation, model mismatch, and evaluator state | Development | [Plant, Twin and evaluator separation](../reports/setup/twin_separation_validation.md) |

## P5 Causal diagnosis foundations

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P5.1 | Specify the time-indexed hierarchical causal graph | Verified scope | [Time-indexed hierarchical graph](../docs/research/DYNAMIC_CAUSAL_GRAPH.md) |
| P5.2 | Specify structural mechanisms, hidden states, and causal assumptions | Verified scope | [Structural mechanisms and causal assumptions](../docs/research/DYNAMIC_SCM_MECHANISMS.md) |
| P5.3 | Agree and implement the probabilistic inference representation | Development | [exact joint-state filter](../docs/research/DYNAMIC_SCM_INFERENCE.md) · [Twelve synthetic checks](../reports/setup/joint_filter_validation.json) |
| P5.4 | Define evidence likelihoods, priors, and calibration procedure | Development | [Likelihood and calibration specification](../docs/research/DYNAMIC_SCM_CALIBRATION.md) · [disjoint weather pilot](../reports/setup/scm_likelihood_pilot.json) |
| P5.5 | Implement dependent, simultaneous-cause belief inference | Development | [Dependent inference](../docs/research/DYNAMIC_SCM_DEPENDENT_INFERENCE.md) · [five verified check groups](../reports/setup/dependent_inference_validation.json) |
| P5.6 | Calibrated unknown-cause and abstention policy for the matched EV fixture | Development | [Validation](../reports/setup/causal_decision_validation.json) |
| P5.7 | Confounded cause and evidence-regime audit | Development | [Identifiability audit](../reports/setup/p5_p6_development_progress.md#identifiability-audit) |
| P5.8 | Matched rule and categorical Bayesian diagnosis baselines | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P5.9 | Matched passive and active diagnostic test evaluation | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P5.10 | Validated bounded intervention effects and uncertainty on separate development windows | Development | [Validation](../reports/setup/causal_decision_validation.json) |
| P5.11 | Versioned causal graph metadata and dashboard contract | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |

## P6 Intervention planning

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P6.1 | Typed operation catalogue | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.2 | Conditional multi-step plan and termination contract | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.3 | Structural plan validation | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.4 | Independent dispatch safety and authority | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.5 | Matched Twin candidate evaluation | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.6 | Expected and robust loss objectives | Development | [Approved policy and evidence](../reports/setup/p5_p6_development_progress.md) |
| P6.7 | Bounded isolated diagnostic probe | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.8 | Durable staged dispatch, observation verification and replan signal | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |
| P6.9 | Matched intervention variant and ablation strategies | Development | [Scope and validation](../reports/setup/p5_p6_development_progress.md#accepted-development-scope) |

## P7 Architecture foundations

| Task | Completed scope | Status | Evidence |
| --- | --- | --- | --- |
| P7.1 | Shared agent prompts, public snapshot, role permissions and structured model decisions | Development | [Development evidence](../reports/setup/phase7_development_progress.md) |
| P7.2 | Centralized simulator coordination | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.3 | Hierarchical simulator coordination | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.4 | Bounded peer coordination and disagreement fallback | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.5 | Shared SCM and Twin boundaries with matched public evidence | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.6 | Failure and authority containment | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.7 | Matched trace and budget instrumentation | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.8 | Typed point-specific Replace and Cascade adapters | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.10 | FastAPI and PostgreSQL runtime queue | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.11 | Durable LangGraph approval, checkpoint and worker recovery | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.12 | Pinned Compose startup, migration and isolated worker restart | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.13 | Bilingual React shell | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.14 | Timestamped CityLearn charts, estimates and Twin prediction statuses | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.15 | Workflow and causal explorers with single-action ablation | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.16 | Bilingual confirmed preferences and validated dispatch trace | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |
| P7.17 | Validated CityLearn execution view | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.18 | Durable queued lab and cancellation | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#verified-runtime-and-platform) |
| P7.21 | Optional infrastructure assessment and recorded deferral criteria | Development | [Development evidence](../reports/setup/phase7_development_progress.md) |
| P7.22 | Bilingual preference-to-verification, saved replay and runtime isolation | Development | [Scope and validation](../reports/setup/phase7_development_progress.md#phase-7-follow-up-verification) |

The [completed-task audit](../reports/setup/completed_task_audit.md) groups follow-up corrections, reruns and remaining research limits. M1 and M2 are verified for their recorded scopes. M3 is complete for development. M4 is complete for development. M5–M8 remain open.
