# HEMS thesis project handoff

Updated 2026-11-30. **Causal Diagnosis and Digital-Twin-Guided Adaptation for Preference-Aware Home Energy Management with LLM Agents** studies whether a home controller can diagnose changes from eligible evidence and recover safely by testing candidate interventions in Digital Twins. The current repository has verified simulator, benchmark, controller, Twin and causal-inference foundations. **Current work is the broader P5/P6 acceptance extension before P8**, following the [sequential register](../docs/planning/PHASE_5_6_COMPLETION_SEQUENCE.md). P7.9 remains open. Start with the [contributor instructions](agent.md), [completed evidence](COMPLETED_TASKS.md) and [remaining task requirements](REMAINING_TASKS.md).

## Research scope and agreed behavior

The initial study uses one simulated home with HVAC, EV charging, PV, a stationary battery and fixed loads. English benchmark requests become versioned, confirmed contracts. Preserve hard constraints and soft priorities separately. The reference example targets 23 °C with a 22.5–23.5 °C occupied band. Ask for a missing EV departure deadline or target. Report infeasibility, distinguish it from a limit or timeout, and obtain confirmation before relaxing a resident requirement. The default soft objective is electricity cost. Score active violations immediately, including after a preference or occupancy boundary.

The core architecture is hierarchical. LLM agents interpret requests, reason about candidate causes with Dynamic SCM tools and select typed interventions. LP/MILP performs numerical scheduling. An independent deterministic gate checks the active contract, authority, device limits, and freshness at execution. Approved HVAC, EV and battery schedules may execute within the confirmed requirements. Use receding-horizon and event-triggered replanning, bounded conditional plans and validated fallback. Fallback, acknowledgments and observed recovery are separate trace outcomes. Active probes require explicit approval of a bounded policy. Operational Twin candidate fitting and testing may run in isolation. Promotion initially requires authorization, and versioned rollback is retained.

Use a timestamped evidence store with role-specific views. Measurements have source and availability boundaries. Forecasts have issue and target boundaries. Confirmed plans can describe future intent. Latent plant parameters, injected truth, future realized trajectories, privileged feasibility, and evaluator labels remain private. Keep observation, estimate, prediction, command, acknowledgment and observed outcome distinguishable in records and UI. The freeze/activation policy applies to parameters. Twin state may update from eligible observations.

Sources: [Research scope](../docs/research/RESEARCH_SPECIFICATION.md), [degradation design](../docs/research/DEGRADATION_SPECIFICATION.md), [information access](../docs/research/INFORMATION_ACCESS_SPECIFICATION.md), [component contracts](../docs/research/COMPONENT_CONTRACTS.md), [architecture](../docs/research/ARCHITECTURE_REVIEW.md).

## Questions, comparisons and endpoints

| Study | Comparison and primary interpretation |
| --- | --- |
| RQ1 / H1 | Full causal workflow versus diagnosis-free LLM replanning. Primary contrast is the paired difference in verified recovery success. |
| RQ2 / H2a and H2b | Dynamic SCM versus adapted rule and Bayesian diagnosis in a shared downstream workflow. Diagnose root cause sets at a fixed cutoff and report calibration and abstention separately. |
| RQ3 / H3 | Twin-rollout ranking versus the frozen no-ranking condition, retaining candidate generation, scheduling and validation. Finite-candidate replay regret is secondary. |
| RQ4 / H4 | Selective active diagnosis versus passive-only on the predeclared eligible cohort. Report diagnostic value, delay and probe burden. |
| RQ5 / H5 | Test LLM-only, Jev Replace and calibrated Cascade separately at D1 routing, D2 diagnostic tool choice and D5 intervention choice. Freeze a development-selected combination for a fresh held-out comparison. Evaluate recovery non-inferiority with a frozen margin and lower inference cost. |

The four core methods are full workflow, diagnosis-free LLM, optimizer-only and rule-based HEMS. Supplementary studies cover single-action intervention, centralized and decentralized architectures, direct LLM scheduling, LA-UPAHEM adaptation, the El Makroum EV scheduling adaptation and fixed-workflow model backbone comparisons. The initial Jev study leaves D3 hypothesis disposition, D4 information acquisition and D6 loop control fixed. Compare Gemini/GPT/Qwen-family backbones only after selecting exact versions and freezing workflow, tools, memory policy, initial evidence, contracts and budget. Separate fixed-evidence replay from closed-loop results.

The primary denominator is all assigned, independently recoverable reactive episodes with common violating handover states. Recovery requires sustained original-contract restoration by the cutoff for the full verification window, all deadlines met, physical safety and authority compliance. Method failures stay in the denominator. Separate prevention, infeasibility, healthy, language-interface and unknown-cause cohorts. Undetermined feasibility and negotiated resolution have separate outcomes. Report paired effects with 95% intervals grouped by physical scenario, and freeze sample size, repeats, multiplicity, tolerances, timing, loss weights and the Jev margin before final execution. Track comfort degree-hours, EV shortfall in kWh, physical burden by unit, cost, unnecessary interventions where omission replay is assessable, and computational overhead.

Sources: [Revised proposal sections](../docs/proposals/RESEARCH_REVISIONS_EN.md), [evaluation design](../docs/research/EVALUATION_SPECIFICATION.md), [formulas and analysis](../docs/research/METRICS_PROTOCOL.md).

## Simulator and benchmark

- CityLearn **3.2.0** at commit `fd86484b8b438f03eb40c3ec06dc90caa349842d`, Alameda building `resstock-amy2018-2021-release-1-102040`, Python 3.11 and the locked project `.venv`. Keep the recovered custom plant, original dataset and frozen sizing reference distinct. Do not modify pinned vendor files, automatically size equipment, or replace audited inputs in place. [Simulator configuration](../configs/simulation/simulator.json) · [Setup and recovery instructions](../README.md)
- Simulator intervals are hourly. The first LSTM prediction settles during local interval 13, and controlled HVAC starts at local step 14. Combined HVAC commands are positive for heat and negative for cooling. Observe configured action/observation names and bound checks. Report opening state, settled interval and next observation separately. EV demand and tariffs are synthetic. Civil-clock/DST interpretation and full-year physical generalization remain outside the established evidence. [Episode checks](../reports/setup/episode_contract_validation.md) · [EV and tariff checks](../reports/setup/ev_tariff_validation.md)
- Five scenario families are confirmed preference drift, forecast error, Twin mismatch, equipment degradation and planning/delivery failure. Implemented witnesses cover thermal/EV/battery/PV derating, capacity and efficiency loss, PV/weather/load forecast bias, Twin thermal and efficiency mismatch, delayed/missing/stale plans, and selected combinations. The HVAC-to-EV cascade requires a validated shared-load guard. The resulting EV shortfall is a mediated symptom, with no automatic second equipment label. [Benchmark design](../docs/research/BENCHMARK_DESIGN.md) · [Development scenario evidence](../reports/setup/p2_development_status.md)
- The benchmark records keep public input, private evaluator truth and run outputs separate. Seeded scenario/English request generation retained human-approved semantics and disagreements. Feasibility and recovery eligibility use independent witnesses or conditional certificates, with separate `undetermined` cases. The local evaluator package includes a manifest, scorer, replay and multiple valid plan verification. Public distribution requires rights review. [Record and package design](../docs/research/BENCHMARK_PACKAGE_README.md) · [Source and license audit](../docs/research/BENCHMARK_SOURCE_AUDIT_V1.md)

| Frozen development split | Start row | Authorized row envelope, inclusive |
| --- | ---: | --- |
| Fit winter | 240 | 216–318 |
| Calibration spring | 2568 | 2544–2646 |
| Development summer | 4344 | 4320–4422 |
| Reserved test autumn | 6744 | 6720–6822 |

The allocation uses 72 transitions, seeds 2022/2023 and two paraphrase slots, yielding 16 grouped assignments. History and forecast margins are distinct from the runtime cutoff. The reserved scenario is 70% heating capacity combined with a 20% PV overforecast. This test window was kept reserved in the follow-up pilots. The roster does not freeze the final sample size or all experiment conditions. [Split manifest](../configs/simulation/benchmark_split_candidate_v1.json) · [Split review](../reports/setup/benchmark_split_review.md)

## Completed phases and key evidence

| Phase | Verified scope and results |
| --- | --- |
| P0.1–P0.5 | Agreed research, degradation, access, component and evaluation specifications. The 2026-11-20 revision defines the current RQ1–RQ5 and D1/D2/D5 mapping. |
| P1.1–P1.9 · M1 | Source/weight/building and 29 payload hash checks, exact annual sizing reproduction, EV/tariff fixtures, episode/reset/warm-up checks, seasonal reference reproduction, AC-bus/device checks, determinism/export/KPI audits. Scenario-bounded evidence. |
| P2.1–P2.15 · M2 | Healthy and degraded fixtures, time/role projection, counterfactual pairs, source/novelty inventory, typed records, reviewed English requests, feasibility and recovery witnesses, guarded grouped splits and checksummed local package. |
| P3.1–P3.7 · M3 | Implemented rule-based control, MILP plus independent gate, direct model scheduling, scoped LA-UPAHEM HVAC/storage and El Makroum EV adaptations. All 16 matched development EV runs met their targets. Neither evaluated thermal baseline maintained its band. |
| P4.1–P4.7 | Frozen Reference Twin, versioned Operational Twin, synchronized evidence/residuals, isolated rollouts, authorized calibration/promotion and rollback in a disposable registry, and a matched plant/model separation study. |
| P5.1–P5.5 | 57 structural nodes, 128 explicit relations and 10 persistence relations. Implemented exact log-domain joint filtering and the dependent inference interface with evidence deduplication. Pilot priors/transitions/weights are synthetic or non-transferable where noted. |

See the [completed-task evidence register](COMPLETED_TASKS.md) for all 82 task IDs and links. The [re-audit](../reports/setup/completed_task_audit.md) fixed delayed observation projection, split index/budget validation, nonfinite dispatch and truncated transport handling, log-likelihood underflow and immutable inference provenance.

## Current technical results and unresolved prerequisites

**Thermal scheduling.** HVAC remains in scope for final comparison. MPC admissible-command and EV scheduling development checks passed. The provisional thermal model and tested replacements still certify some in-band predictions while CityLearn remains outside. The settled-sensor pilot used prior irradiance, occupancy and heating/cooling electricity proxies. On spring data it improved the matched history model from 1.04 to 0.48 °C one-hour MAE, with 26 false in-band outcomes among 62 in-band predictions. The earlier trajectory fit also missed comfort and had lower one-hour MAE on the matched comparisons. No candidate was promoted. The final comparison needs validated issue-time thermal inputs, a justified predictive acceptance criterion, supported closed-loop outcomes and frozen budgets. [MPC formulation and pilot evidence](../docs/research/MPC_MILP_FORMULATION.md) · [Settled HVAC receipt](../reports/setup/settled_hvac_pilot.json)

**Twin checks.** The Reference Twin isolates frozen nominal physics and parameters from the plant. Numerical LSTM parity used complete evaluator-only inputs in an initial window. Runtime thermal rollouts still lack validated irradiance, occupancy and demand features. Operational candidate versions are digest-addressed. Tests cover isolation and guarded lifecycle transitions. Equal and opposite battery-efficiency changes can cancel a plant-minus-model residual, so a near-zero residual alone cannot establish health. [Reference Twin](../reports/setup/reference_twin_validation.md) · [Twin lifecycle](../reports/setup/twin_calibration_validation.md) · [Separation witness](../reports/setup/twin_separation_validation.md)

**Weather and causal inference.** The settled weather likelihood transferred poorly from winter to spring under a balanced prior (Brier 0.4586 versus 0.25 prior-only). A separate issue-time rule matched all 16 nominal and identified all 16 perturbed forecasts from the known Alameda algorithm with public source history. That rule establishes generator consistency on those fixtures. The exact P5.5 filter supports simultaneous and unmodeled mass, keeps finite log likelihoods distinct from structural zeros, and rejects out-of-episode, reused or future evidence. Its synthetic validation did not calibrate real priors, transition dynamics, likelihoods or abstention. [Calibration](../docs/research/DYNAMIC_SCM_CALIBRATION.md) · [Dependent inference](../docs/research/DYNAMIC_SCM_DEPENDENT_INFERENCE.md)

**LA-UPAHEM and baselines.** The approved pilot uses typed candidates and scripted model roles, with actor-only warm starts. Neither one- nor four-fit budgets improved the revised band. In the one-fit spring diagnostic, both actors requested cooling during all 58 controllable intervals below the warm band. The direction gate blocked them. A separately labeled thermostat fallback reduced the retrained burden from 423.71 to 240.63 °C-hours at higher cost. The standalone thermostat had lower burden than the hybrid in summer. Keep this experimental variant separate in comparisons. El Makroum is an approved supplementary EV-only adaptation. [Adaptation evidence](../docs/research/LA_UPAHEM_ADAPTATION.md) · [Baseline register](../docs/research/BASELINE_FIDELITY.md)

**Live Qwen integration.** The project tracks `gapgpt-qwen-3.6` through GapGPT Responses at `https://api.gapgpt.ir/v1`. Nonsecret settings use the [provider configuration](../configs/simulation/gapgpt_model.json). The runner reads `HEMS_LLM_API_KEY` from the Git-ignored root `.env` on each invocation, with an optional one-run hidden prompt. The HTTP adapter receives the credential. Receipts contain the model result and validation metadata. The live mixed smoke initially rejected a comfort miss and later a malformed response. Prompt v3 exposes the first interval passive temperature and ending band. The parser accepts plain JSON or one JSON-only Markdown fence, checks the request ID and fields, and independently validates the schedule. The accepted live mixed result was 22.50 °C then 22.54 °C for a range of 22.5–23.5 °C, with 17.5 kWh against a 15 kWh EV minimum. No device commands ran. Twenty offline checks passed. A synthetic pass is separate from live closed-loop results and thermal validation. [Runner instructions](../docs/research/DIRECT_LLM_SCHEDULING.md) · [Accepted live receipt](../reports/setup/direct_llm_live_hvac_ev_smoke.json)

## Repo map and execution

| Location | Responsibilities |
| --- | --- |
| [Simulator modules](../src/hems_sim/simulation) | Environment adapters, forecasting, degradation, delivery, public/evaluator records, split gate and development scorer |
| [Controller modules](../src/hems_sim/controllers) | Rule, MPC and independent validator, direct/agentic adapters and project-local model configuration |
| [Twin modules](../src/hems_sim/twins) | Frozen Reference, Operational versions, synchronization, residuals, isolated rollouts and calibration |
| [Diagnosis modules](../src/hems_sim/diagnosis) | Joint log filter and likelihood building blocks, dependent inference and declared-forecast consistency |
| [Experiments](../src/hems_sim/experiments) · [Simulation scripts](../scripts/simulation) | Run/export code, adapted baseline experiments, replay, validation and analytical pilots |
| [Validation receipts](../reports/setup) · [Tests](../tests) | Stored evidence and scoped tests. Never treat a recorded number as a newly run test. |
| [Proposal and literature site](../docs/site/index.html) · [Research records](../research/literature) | Bilingual presentation and 29 reviewed local articles with 293 figure views |
| [Platform specification](../docs/research/PLATFORM_SPECIFICATION.md) | The bilingual React lab, FastAPI, PostgreSQL, LangGraph and a worker run together in Compose for the bounded EV fixture. The progress report records which research comparison and Jev features are pending. |

Run offline validation from the repo root, with the recovered data and pinned runtime available.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/simulation/validate_setup.py
.\.venv\Scripts\python.exe scripts/simulation/validate_dependent_inference.py
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py
.\.venv\Scripts\python.exe agent/scripts/backlog/build_backlog_page.py
~~~

The preview integration test needs loopback access. For a specifically authorized synthetic Qwen run, add `--live --gapgpt --mixed-hvac-ev` to the direct runner. Keep API keys in `.env`, outputs and environments out of Git, and locked baseline artifacts intact. One-off synthetic validation does not authorize a full live campaign or publication. Budget approval, run roster and exact model versions belong in the final manifest.

The [Phase 5 and 6 progress report](../reports/setup/p5_p6_development_progress.md) records the completed P5.7 identifiability audit, the P6.6 expected and robust loss policy, and the verified isolated EV probe and dispatch reconciliation fixtures.

## Work order and open approvals

1. **Finish the broader P5/P6 gates first.** The shared home executor and bounded simulator witnesses now pass. Online calibrated diagnosis, automatic probe selection and meaningful whole-home passive/single-action contrasts remain open. P7.9 still needs versioned Jev scores and independent labels, but does not supersede the researcher's requested work order.
2. **Build the hierarchical core and shared services.** Integrate the validated diagnosis and intervention adapters, using development-specific support checks. Additional thermal prediction and runtime observation validation remain prerequisites for final experiments.
3. **Compare alternative topologies.** Keep approved active probes isolated and bounded. All normal workflows preserve the independent validator.
4. **Freeze, evaluate and report.** P8 requires scoped cohorts, validated diagnosis and thermal forecasts where needed, a validated formula scorer, comparable models and budgets, explicit reporting of blocked or unsupported runs, and an approved statistical plan before held-out runs. P9 turns measured results into a reproducible manuscript, with venue, corpus rights and publication handled explicitly.

Detailed prerequisites and expected closure evidence for each task are in [Remaining tasks](REMAINING_TASKS.md). Change the canonical [project backlog](../docs/planning/PROJECT_BACKLOG.md) only when the scoped deliverable and validation evidence exist, then regenerate the site tracker and reconcile the agent task registers.
