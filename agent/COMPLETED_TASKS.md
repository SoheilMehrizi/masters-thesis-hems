# Completed thesis tasks and supporting evidence

Snapshot dated 2026-11-24. All 48 checked task IDs from the [canonical backlog](../docs/planning/PROJECT_BACKLOG.md) appear below. The phase and status describe the verified scope. See the [project handoff](PROJECT_HANDOFF.md) for the current results and open validation.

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

The [completed-task audit](../reports/setup/completed_task_audit.md) groups follow-up corrections, reruns and remaining research limits. M1 and M2 are verified for their recorded scopes. M3 is complete for development. M4–M8 remain open.
