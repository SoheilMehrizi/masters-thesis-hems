# Remaining thesis tasks and acceptance criteria

Reviewed 2026-11-30. The researcher requested finishing the broader P5/P6 gates before starting P8. Follow the [sequential acceptance register](../docs/planning/PHASE_5_6_COMPLETION_SEQUENCE.md); online diagnostic/probe integration and meaningful whole-home ablations remain next. P7.9 remains open independently. This execution guide expands the unchecked tasks in the [canonical backlog](../docs/planning/PROJECT_BACKLOG.md): three in P7, thirteen in P8 and eight in P9 (P8.1 and P8.4 closed 2026-12-06 by the frozen protocol and the held-out confirmatory test; their rows are kept below for reference). Four milestones (M5–M8) also remain unchecked. Requirements below interpret the agreed scope. Any numerical policy, selection criterion or experimental budget still open must be justified by development evidence and frozen at the appropriate gate.

## Remaining gates within completed P5/P6 development tasks

P5 and P6 checkmarks record bounded development acceptance, not validation of every device, cause or closed-loop experiment. The [2026-11-28 repair report](../reports/setup/phase5_6_7_issue_audit.md) records code fixes and fresh checks. These research and integration gates are still unfinished:

| Area | Unfinished work |
| --- | --- |
| P5 likelihoods and diagnostic policy | Calibrate transferable likelihoods, unknown/abstention thresholds and risk/coverage beyond the matched EV and known weather-generator fixtures. Validate concurrent faults, multi-step dynamics and thermal mechanisms. |
| P5 identifiability and baselines | Validate separating public measurements for battery equipment loss versus Twin mismatch and shared-service versus charger faults; extend matched rule/Bayesian baselines beyond the weather signature. Retain abstention for confounded explanations. |
| P5 active tests and uncertainty | Supply simulator-supported likelihoods and paired outcomes for additional tests; establish uncertainty evidence beyond the sparse one-step empirical error envelope. |
| P6 integration and M5 | Shared home executor, conditional multi-device simulator plans, fresh replans, deadline observation, restart claims and uncertain-delivery handling now have [fresh evidence](../reports/setup/phase5_6_execution_followup.md). General online diagnostic/probe integration and meaningful whole-home passive/single-action variants remain before M5 closure. |
| P6 probes and planning | The 2026-11-27 notebook-study approval already authorizes three isolated one-interval, one-device probes with specified normalized limits. The bounded tool and 12 paired device/window tests pass. Connect value-based selection to supported online diagnosis; retain receding prediction limits before final comparisons. |
| P7 platform follow-up | Verify responsive/authenticated journeys after the dashboard redesign; interval sensor streaming, general experiment orchestration and full prototype parity remain incomplete. New uncommitted multi-device development adapters must not be mistaken for final benchmark comparisons. |

## Unfinished milestones

- **M5:** safe intervention workflow operational (P6); general integration evidence remains separate from bounded fixture completion.
- **M6:** architectures implemented and compared (P7 and P8.6).
- **M7:** experimental results finalized (P8).
- **M8:** publication and reproducibility package ready (P9).

## P7 Architectures and research platform

| Task | Implement or decide | Evidence required to close |
| --- | --- | --- |
| P7.9 Jev gate development | Obtain a versioned Jev scorer and collect independently labeled routine, ambiguous and error-recovery traces for D1, D2 and D5 on the assigned fit and calibration episodes. Freeze the gates with the [calibration command](../scripts/simulation/calibrate_jev_gates.py). | Data-access audit, labels/provenance, coverage and accepted-error diagnostics, and a frozen artifact that passes the agreed support and error limits on independent calibration data. |
| P7.19 Comparisons | Add paired cohort results to the existing EV fixture count view. The backend needs comparable baseline and ablation outcomes for recovery, calibration, comfort, energy and overhead before producing paired intervals. | Denominators and failed/missing runs visible. Filters preserve backend metric definitions for every supported comparison. |
| P7.20 Model settings | Extend the verified GapGPT profile to the selected Jev endpoint and exact model. Validate its ranked-choice schema and bind each enabled decision point to its frozen gate version. | Secret-redaction, unavailable/invalid reply and fallback tests, with settings changes producing new immutable run configurations. |

## P8 Experiments and statistical analysis

| Task | Implement or decide | Evidence required to close |
| --- | --- | --- |
| P8.1 Freeze the protocol | Version the scenario recipe, physical groups, seeds, role-specific evidence, splits, methods, thresholds, budgets and stopping rules. | Approved immutable manifest and an independent split/availability audit before held-out execution. |
| P8.2 Diagnostic performance | Score root sets, calibration, unknown detection, false alarms, abstention and risk/coverage at fixed cutoffs. | Paired per-cohort results against matched diagnostic baselines, with class support and failures retained. |
| P8.3 Multiple and cascading causes | Evaluate single, simultaneous and cascade cases under shared truth and observability, preserving initiators and consequences. | Report cause-set performance, confounded cases, supported mechanisms and outcomes by cohort. |
| P8.4 Passive versus active | Compare passive-only diagnosis with eligible selective probes under the frozen policy. | Paired recovery on the predeclared probe-eligible cohort, diagnostic/time outcomes and induced burden. |
| P8.5 Physical outcomes | Measure observed recovery, constraint violations, comfort burden, EV deadlines, energy/cost and replay-supported unnecessary actions. | Frozen scorer, common units, uncertainty and complete assigned denominators. |
| P8.6 Agent topologies | Compare centralized, hierarchical and decentralized agents with the same contracts, eligible observations, tools, and budgets or explicit matched accounting. | Paired effects and computational overhead with disagreement, failures and timeouts included. |
| P8.7 Direct LLM versus optimizer | Compare live direct scheduling and LLM-orchestrated constrained optimization on common tasks and independent validation. Include HVAC as requested, after validated thermal prediction is available. | Frozen model/prompt IDs and budgets, current supported HVAC model, matched trajectories and observed HVAC/EV outcomes. Existing Qwen synthetic receipts verify only the request path. |
| P8.8 Ablations | Execute the agreed diagnosis, Twin ranking, active testing and single-action component comparisons. Keep unaffected parts fixed. | Versioned ablation manifest with component differences, paired outcomes and falsifiable contribution contrasts. |
| P8.9 Robustness and OOD | Test predeclared noise, delays, missing data, model mismatch and held-out combinations/severities. | Separated in-distribution/OOD results and assessability, with no held-out tuning. |
| P8.10 Statistical and failure analysis | Estimate paired effects with grouped confidence intervals, multiplicity control and frozen repeat/sample rules. Analyze null/negative outcomes and errors. | Reproducible code, tables, grouping logic and interpretable uncertainty with exclusions explained. |
| P8.11 Backbones and Jev | Compare fixed-workflow Gemini/GPT/Qwen-family models and point-specific Jev LLM-only, Replace and Cascade. Freeze a development-selected combination before fresh held-out use. | Fixed-evidence and closed-loop reports, model provenance, quality, costs, accepted-error/deferral and the predeclared non-inferiority contrast. |
| P8.12 Formula scorer | Implement the approved metric protocol across task cohorts, including verification windows, EV deadline, hard requirements, negotiated resolution, physical/authority failures and N/A denominators. | Hand-calculated golden fixtures for all listed edge cases, including incomplete windows and failed runs. |
| P8.13 Inference design freeze | Fix RQ1–RQ5 contrasts, Jev margin, inference cost, clustering, multiplicity, sample size and pilot effect/precision assumptions. | Approved analysis plan frozen before final results, with effect definitions and no retrospective margin or endpoint selection. |
| P8.14 Counterfactual replay | Validate common-state finite action set replay and omission-based avoidability under frozen continuation, outcomes, normalization and exogenous realizations. | Branch isolation, reproducible regret/omission fixtures and explicit unassessable-case coverage. |
| P8.15 Cohort reporting | Produce separate language, reactive, prevention, infeasible, healthy and unknown-cause results, preserving separately labeled undetermined cases. | Complete assignment reconciliation, all assigned controller failures and cross-checks of table denominators against frozen manifests. |

## P9 Manuscript and reproducibility

| Task | Implement or decide | Evidence required to close |
| --- | --- | --- |
| P9.1 Novelty and literature | Verify the relevant primary sources, benchmark overlap and adjacent causal/HEMS work. | Traceable source comparisons and a defensible distinction between adapted methods and the project's contribution. |
| P9.2 Contribution statements | Tie contribution claims to verified methods, comparisons and outcomes. Keep empirical claims bounded by cohorts and supported mechanisms. | Claim-to-evidence review for each statement, with null results and unsupported generalizations handled. |
| P9.3 Provenance | Document CityLearn and LSTM pins, dataset/recovered file hashes, synthetic EV/tariff/fault extensions, models and licenses. | Reproducible provenance records plus permissions matrix for distributable materials. |
| P9.4 Methods | Write the mathematical model, causal assumptions, intervention contracts, optimizer, validator and metric definitions. | Cross-check equations, units, time ordering and implementation against frozen versions and worked examples. |
| P9.5 Results and costs | Report matched baselines, adaptations, ablations, physical outcomes, uncertainty and computational cost. | Tables/figures reproducible from frozen run artifacts, with denominators, budgets and failures visible. |
| P9.6 Validity limits | Analyze simulator fidelity, sensor assumptions, thermal limits, label/identifiability limits, sample coverage and external validity. | Explicit simulation-only claims and threats tied to study conditions and observed failures. |
| P9.7 Reproducibility package | Bundle runnable code, pinned settings, instructions and permitted evidence, with a separate procedure for licensed/binary inputs. | Fresh-environment replay or documented artifact verification, run manifests, tested commands and secret/private-data exclusion. |
| P9.8 Submission package | Prepare the manuscript and supporting package for the agreed venue. | Venue choice and formatting confirmed, reproducible artifacts and review-ready files. Actual submission is a separate action. |
