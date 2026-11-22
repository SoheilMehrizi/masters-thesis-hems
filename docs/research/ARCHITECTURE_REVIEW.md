# Proposed architecture for decision-point review

Date: 2026-11-20. Status: researcher-approved decision-point scope, not an implemented system.

This review preserves the agreed component and information-access contracts. It
supports the English proposal/backlog revision. On 2026-11-20 the researcher
approved separate D1/D2/D5 LLM-only, Replace and calibrated Cascade studies,
followed by a frozen selected combination; D3/D4/D6 remain unchanged initially. Existing manuscript prose is not edited.

## Recorded scope from the latest discussion

- One simulated home; no physical equipment deployment in this stage.
- Revise only contributions, research gap, research questions and hypotheses in
  the manuscript; preserve other introduction and related-work prose.
- Define formula-based metrics and a reproducible English-language benchmark.
  Use `request_feasibility` instead of `Programmable`; support feasible,
  infeasible and undetermined with assumptions, evidence and evaluator provenance.
- Resolve preference conflicts through confirmed priorities or clarification;
  changing a hard requirement still needs explicit resident confirmation.
- Use a physics-informed initial causal graph with estimable parameters; display
  the graph in the bilingual English/Persian dashboard.
- Permit bounded simulated probing in principle. Numerical device limits,
  durations, budgets and validation remain to be specified before execution.
- React frontend, FastAPI backend (working selection), PostgreSQL, Docker;
  LangGraph workflow orchestration and LangChain model/tool adapters in backend.
  Redis and vector storage are conditional dependencies, not mandatory services.
- No assumed numerical resource ceiling. Proceed step by step without starting
  implementation merely because it appears in the backlog.

## Closed-loop method

```mermaid
flowchart TD
 U[Resident request and priorities] --> P[LLM preference interpretation]
 P --> C[Clarify and confirm versioned contract]
 C --> E[Eligible evidence snapshot]
 S[CityLearn plant: one home] --> O[Observation and execution adapters]
 O --> E
 E --> M[Deterministic monitoring]
 M --> R{D1: workflow route}
 R -->|Routine scheduling| N[LP/MILP schedule solver]
 R -->|Investigate| T{D2: diagnostic tool selection}
 T --> G[Dynamic SCM inference]
 G --> H{D3: hypothesis disposition}
 H -->|More evidence| B{D4: bounded probe selection}
 B --> V[Independent validation and authority gate]
 H -->|Supported or uncertainty-aware response| I[Typed intervention candidates]
 I --> N
 N --> W[Operational Twin candidate rollouts]
 W --> K[Deterministic outcome scoring and ranking]
 K --> A{D5: intervention selection}
 A --> V
 N -->|Routine plan| V
 V -->|Valid and fresh| X[Execute next interval or conditional step]
 X --> S
 V -->|Rejected or infeasible| F[Validated fallback or clarification]
 F --> C
 F -->|Fallback candidate| V
 O --> Z[Independent observed-outcome verification]
 Z --> Q{D6: continue, replan or report}
 Q --> R
 Q -->|Verified result| U
 E --> RT[Frozen Reference Twin: estimated state]
 E --> OT[Versioned Operational Twin: estimated state]
 RT -->|Reference predictions and residuals| G
 OT --> W
 I --> CAL[Isolated model fitting and validation]
 CAL --> AP[Approval before model promotion]
 AP --> OT
```

Edges describe data/control dependencies, not a causal graph. The diagram
compresses repeated workflow steps: diagnostic tools can be called iteratively;
every conditional intervention step returns through validation and verification.
Forecast correction, state synchronization, delivery retry, rescheduling and
approved model promotion are different typed interventions, not all optimizer
outputs. Rollouts evaluate their downstream control consequences where supported.
User clarification is represented by explicit responses, never invented by a Twin.
Probe outcomes return through plant observations to diagnosis. Probe actions must
pass the same physical/authority checks plus their own bounded policy.

The routine path does not require a diagnostic LLM call each interval. D1 can be
invoked only after deterministic event classification; forced physical-limit
handling and required validation cannot be suppressed by a learned router.
D6 does not decide whether recovery is true: the independent verifier does that.
Failed verification returns to diagnosis or fallback, subject to a bounded loop
budget. Persist unresolved failure rather than looping indefinitely.

## Candidate decision-model interfaces

| ID | Decision | Input | Output candidates | Immutable boundary |
| --- | --- | --- | --- | --- |
| D1 | Workflow routing | Event, contract, observed state, workflow status | Diagnose, routine replan, clarify, fallback | Cannot bypass mandatory checks |
| D2 | Diagnostic tool choice | Competing hypotheses, eligible evidence, remaining budget | Residual check, SCM query, history retrieval, supported state check | No hidden truth or unrestricted retrieval |
| D3 | Hypothesis disposition | SCM results and evidence provenance | Supported hypothesis set, investigate, unknown, abstain | Model choice is not a true fault label; support multiple causes |
| D4 | Information acquisition | Diagnostic uncertainty, eligible probe catalogue, budget | Passive observation, bounded probe, clarification | Independent probe-policy validation |
| D5 | Intervention choice | Typed candidates, feasibility, Twin outcome vectors, priorities | Candidate ID, more evidence, abstain/fallback | Cannot override constraints or manufacture a numerical schedule |
| D6 | Loop control | Independent verification status, workflow budget | Continue, replan, report completed or unresolved | Cannot relabel failed recovery as success |

Candidate modes are LLM-only, decision-model REPLACE, and calibrated CASCADE.
For CASCADE, accepted typed choices use a point-specific calibrated gate; invalid,
uncertain or unavailable output defers to the original LLM path. The subsequent
independent validator remains mandatory. LLM failure goes to validated fallback
or explicit unresolved status. Generative arguments and requests outside the
candidate catalogue retain an explicit OTHER/defer route.

Approved first study: D1, D2 and D5 separately, then a frozen selected
combination on held-out episodes. D3/D4/D6 are optional additional experiments.
This scope was accepted by the researcher on 2026-11-20. Hold evidence eligibility,
candidate generation, tool contracts and output schema constant. Report recovery,
violations, accepted decision error, deferral, latency and total cost together.
Calibrate on development trajectories, including mistakes; evaluate both common
states and each controller's own closed-loop trajectories.

## Deployment and evaluation boundary

```mermaid
flowchart LR
 UI[React: EN / FA dashboard] --> API[FastAPI]
 API --> WF[LangGraph workflow service]
 WF --> LC[LangChain model and tool adapters]
 WF --> CORE[Diagnosis / Twin / solver / validator services]
 WF --> SA[CityLearn execution adapter]
 API --> REPO[Repository interfaces]
 WF --> REPO
 REPO --> DB[(PostgreSQL)]
 WF --> TRACE[Backend trace and metrics events]
 TRACE --> UI
 LAB[Experiment manifests and runner] --> WF
 LAB --> PLANT[Seeded plant and fault injection]
 SA --> PLANT
 PLANT --> PRIVATE[Evaluator-only truth and labels]
 PRIVATE --> SCORE[Offline scoring]
 TRACE --> SCORE
 SCORE --> UI
```

All scientific computation, scoring and orchestration execute in the backend.
Frontend interactions submit validated configurations and render backend results.
The runtime evidence interface cannot query private labels, hidden plant
parameters, future realizations or privileged feasibility results. Evaluator
results shown in the dashboard must not be fed back into runtime decision inputs.
The plant and both Twins are isolated instances with versioned state and parameters;
the same simulated plant is not both intervention predictor and outcome oracle.

Use strategy interfaces for diagnostic engines, decision policies, ranking and
probe policies; adapters for CityLearn/models; repositories for storage; a
versioned workflow state machine for execution and resumable traces. Experiment
configuration selects compatible module variants, rejects invalid combinations
and persists a complete manifest. Core single-factor comparisons precede selected
factorial interactions; an exhaustive Cartesian product is not presumed necessary.

## Causal graph semantics

Build a time-indexed graph of domain variables, not an all-to-all graph of software
modules. Example mechanisms include weather and HVAC delivered power affecting
next-step indoor temperature; charging power and efficiency affecting next-step
EV/battery energy; PV, loads and device powers determining grid import; and tariffs
with import/export energy determining cost. Confirmed preferences affect schedules
and outcome thresholds, not physical temperature directly. Execution failures
affect delivered actions; equipment degradation affects action-to-output mechanisms;
forecast errors and model mismatch affect predictions and planning.

Each edge needs a mechanism, units, temporal lag, assumptions and validation
evidence. Show observed versus latent variables, model version and uncertainty.
Keep unknown causes and abstention. A physically motivated graph is a hypothesis;
its existence does not establish identifiability or reduced error.

## Ablation mapping

- RQ1: full versus diagnosis-free LLM planning; preserve scheduling, validation,
  observations and other common components as far as logically compatible.
- RQ2: replace Dynamic SCM diagnosis with adapted rule and Bayesian diagnostic
  strategies under comparable evidence and intervention interfaces.
- RQ3: remove rollout-based ranking while retaining candidate generation and
  independent validation; freeze the alternative selection rule.
- RQ4: disable active probes while retaining passive evidence and the same
  diagnostic engine; account for probe cost, delay and induced violations.
- RQ5: replace only selected D1–D6 decision policies; do not replace the SCM,
  numerical solver or independent validator as part of this comparison.

## Sources and review limitations

- `COMPONENT_CONTRACTS.md` and `INFORMATION_ACCESS_SPECIFICATION.md`: current
  agreed workflow, authority and hidden-truth boundaries.
- `research/literature/analyses/article-25.json` and the supplied article-25 report:
  JevAgentHarness typed decisions and integration modes (pp. 3–4), calibration and
  held-out combination tests (pp. 6–8), schema/adapter discussion (pp. 18–26), and
  shift limitations (pp. 40–41). Local reviewed manuscript evidence; external
  availability, APIs and model releases are not independently verified here.
- User-supplied `draft.pdf`: text inspection of contributions and central
  hypothesis (p. 3) and research gap/hypothesis (pp. 7–8). No PDF modification or
  visual/typesetting review was performed.

Current companion specifications: [English research sections](../proposals/RESEARCH_REVISIONS_EN.md),
[metrics](METRICS_PROTOCOL.md), [benchmark](BENCHMARK_DESIGN.md), and
[platform](PLATFORM_SPECIFICATION.md). Exact Jev model/API availability, numerical
calibration and implementation validation remain pending. The benchmark search
found related resources, not a verified full-task replacement; novelty remains
conditional on the documented overlap audit and validated resource delivery.
