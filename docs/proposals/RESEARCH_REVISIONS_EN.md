# Revised research gap, contributions, questions and hypotheses

Revision: 2026-11-20. These English replacement sections are scoped to the
contributions and central hypothesis on draft.pdf p. 3, and Research Gap and
Hypothesis on pp. 7–8. Other introduction and related-work prose remains unchanged.
The source PDF is preserved. This is a research proposal, not a report of results.

## Research gap

Existing research provides important components of preference-aware home energy
management: natural-language constraint elicitation, constrained scheduling,
building fault diagnosis, digital-twin prediction and agentic tool use. The open
question addressed here is whether distinguishing among competing causes of
degradation improves the choice and observed outcome of corrective interventions
in a coupled residential energy system. Similar symptoms may arise from changed
requirements, forecast errors, model mismatch, equipment degradation or execution
failures, while calling for different responses. A correct fault label alone does
not establish successful recovery, and a favorable twin prediction does not
establish that an executed intervention restored the resident's requirements.

The proposed study therefore examines the incremental value of explicit causal
diagnosis, twin-based intervention ranking and selective information acquisition
within an otherwise controlled diagnosis-to-recovery workflow. It separates these
effects from the benefits of numerical optimization, deterministic constraint
checking and the underlying language model. A supplementary study tests whether
typed decision models can reduce decision overhead while retaining recovery
performance at selected workflow points.

Related benchmarks cover natural-language device commands, personalized household
reasoning, anomalous smart-home states, preference-to-constraint translation,
building control and HVAC fault diagnosis. The reviewed resources do not establish
a ready-to-use benchmark combining English requests, coupled HVAC/EV/PV/storage
dynamics, controlled cross-layer disturbances, isolated evaluator truth and
post-intervention recovery verification. This motivates a reproducible executable
benchmark assembled around the validated CityLearn environment. Its novelty lies
in this evaluation capability, subject to a continuing overlap audit, rather than
in being the first smart-home language dataset. See the source comparison and
construction protocol in [Benchmark design](../research/BENCHMARK_DESIGN.md).

## Proposed contributions

1. **A cross-layer causal diagnosis formulation for preference-aware HEMS.**
   A time-indexed, physics-informed structural causal model will connect permitted
   evidence to competing explanations across preference, forecast, model,
   equipment and execution layers. The formulation will represent simultaneous
   causes, uncertainty and abstention, and be evaluated against adapted rule-based
   and Bayesian diagnostic engines under comparable evidence access.
2. **A diagnosis-to-intervention method with observed recovery verification.**
   Typed candidate interventions will be evaluated through isolated digital-twin
   rollouts, translated into constrained schedules where needed, independently
   validated and executed in bounded steps. Selective diagnostic probes will be
   evaluated as an information-acquisition component. Recovery will be determined
   from subsequent simulator observations against the original confirmed
   requirements, rather than inferred from diagnosis confidence or plan validity.
3. **An executable benchmark for preference-conditioned HEMS recovery.**
   The study will develop versioned English requests, structured preference
   contracts, controlled disturbance episodes, feasibility evidence and an
   independent scoring harness. The benchmark will support multiple valid plans,
   paired controller comparisons and isolated fault labels, with grouped held-out
   scenarios and documented synthetic-data provenance. Release readiness requires
   validation, baseline results, licensing review and reproducibility evidence.
4. **A controlled evaluation of component value and decision delegation.**
   Matched experiments will quantify recovery, violations, diagnostic performance,
   intervention outcomes and computational overhead. The supplementary delegation
   study will compare LLM-only, Jev Replace and calibrated Jev Cascade at workflow
   routing, diagnostic-tool selection and intervention selection, first separately
   and then as a frozen selected combination on held-out episodes.

The bilingual dashboard and containerized implementation are research instruments
supporting inspection and reproducibility; their presence alone is not a
methodological novelty claim. Contributions 1–3 are the core research deliverables;
contribution 4 provides their evidence and a supplementary efficiency study.

## Research questions and measurable hypotheses

Let R_m denote verified recovery success rate for method m on the same eligible
reactive episodes. F denotes the full method, L diagnosis-free LLM replanning,
R rule diagnosis, B Bayesian diagnosis, T the method without Twin ranking and
P passive-only diagnosis. All rates are proportions; report differences multiplied
by 100 as percentage points. Definitions are in [Metric protocol](../research/METRICS_PROTOCOL.md).

| ID | Research question | Prespecified directional hypothesis and contrast |
| --- | --- | --- |
| RQ1 / H1 | Does the full system improve verified recovery over diagnosis-free LLM replanning? | H1: R_F − R_L > 0. Null: R_F − R_L ≤ 0. This is the primary confirmatory contrast. |
| RQ2 / H2a,b | Does explicit causal diagnosis improve recovery relative to rule-based and Bayesian diagnosis? | H2a: R_F − R_R > 0; H2b: R_F − R_B > 0. Diagnose root causes separately with macro-F1, calibration and abstention. A claim of superiority to both requires both contrasts. |
| RQ3 / H3 | Does Twin-rollout ranking improve intervention outcomes? | H3: R_F − R_T > 0. Secondary: lower replay-based candidate regret under frozen outcome weights and candidate sets. Keep the scheduling model and validator in both conditions. |
| RQ4 / H4 | Does selective probing improve recovery relative to passive-only diagnosis? | H4: R_F − R_P > 0 on a predeclared probe-eligible cohort. Diagnostic macro-F1, time to supported diagnosis and probe burden are secondary. Do not choose between diagnosis and recovery endpoints after seeing results. |
| RQ5 / H5 | Can Jev delegation improve efficiency while retaining recovery at D1, D2 or D5? | For each frozen point/mode, require R_J − R_LLM > −δ_R and C_J − C_LLM < 0, where C is total inference cost per assigned episode. Select δ_R before held-out testing. Latency and superiority in recovery are secondary outcomes. |

H2–H4 are confirmatory secondary contrasts with multiplicity control. H5 is a
supplementary non-inferiority-plus-efficiency study; reduced cost alone is
insufficient. Require physical-violation and unauthorized-action results alongside
all effectiveness claims. Non-inferiority does not mean equality or guaranteed
safety. Single-action and topology comparisons remain supplementary experiments.

The central hypothesis is that explicit causal diagnosis and twin-guided
intervention selection improve observed verified recovery relative to
diagnosis-free replanning on matched recoverable episodes. The component
hypotheses isolate the contribution of the diagnostic engine, rollout ranking and
active information acquisition. All proposed improvements remain empirical
questions in a single-home simulation setting.

## Review of the existing draft

The draft already distinguishes diagnosis, adaptation and verified recovery and
correctly treats Twin predictions as evidence rather than proof. The original
contributions overlap: cross-layer diagnosis and the overall architecture partly
repeat one another, while an evaluation protocol alone is weak as a standalone
method contribution. The revision gives each claim a concrete artifact and a
comparison capable of falsifying it, adds the executable benchmark, and separates
the supplementary Jev study from the core causal contribution. Broader related-work
rewriting and PDF typesetting are outside this revision.
