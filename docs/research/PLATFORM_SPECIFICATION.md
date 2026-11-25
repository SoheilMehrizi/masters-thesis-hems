# Research platform and bilingual dashboard specification

Design revision 2026-11-20. The local Streamlit simulator and scripted
coordination replay are available. The bilingual React lab, FastAPI job
API, PostgreSQL queue and LangGraph worker have a verified Docker Compose
deployment for the bounded EV fixture. The design below describes the
broader target. [Development status](../../reports/setup/phase7_development_progress.md)

## Architecture and responsibility

React renders the English/Persian interface, including RTL layout, translated
labels, accessible controls and consistent numeric/unit/time formatting. FastAPI
exposes typed backend contracts. All simulation, causal inference, optimization,
Twin ranking, metrics, experiment execution and orchestration run in backend
services/workers. LangGraph owns explicit workflow state, bounded transitions,
checkpoint/resume and approval pauses. LangChain supplies model/tool integrations
behind adapters; it does not replace numerical computation or the validator.

Use a modular backend initially: domain services and strategy interfaces for
diagnosis, decision policy, ranking, probes and controller variants; adapters for
CityLearn and model providers; repository interfaces and transactional persistence
for versioned entities; explicit workflow commands/events for execution. Keep
workers independently executable for long experiments without prematurely
requiring a microservice per research module.

PostgreSQL is the persistent source of truth. Store immutable manifests, preference
versions, run/step records, tool inputs/outputs, observations, model versions,
validation decisions and scoring provenance. Large trajectory artifacts can be
referenced by hash/path with controlled retention. Redis is optional for queues,
transient cache or event fan-out; it must not be the sole run record. If retrieval
requires embeddings, prefer pgvector; Chroma is an explicit alternative requiring
a documented need. Cache keys include all relevant versions, state snapshot,
forecast issue time and evidence policy; never share hidden evaluator results with
runtime tools or reuse a stale plan as valid.

Docker Compose will provide frontend, API, experiment worker and PostgreSQL, with
optional profiles for Redis/vector dependencies. Pin dependencies/images during
implementation; use health checks, migrations, persistent volumes, secret injection,
non-root containers where supported and reproducible commands. No API secrets in
browser storage, committed manifests or exported traces.

## User-facing modules and acceptance

| Module | Required behavior | Acceptance evidence |
| --- | --- | --- |
| Home and Twin view | Graphical HVAC/EV/PV/storage/grid/weather/occupancy state, synchronized time-series and flows | Distinguishes plant observation, state estimate and Twin prediction; units/timestamps, missing channels and source versions are visible; no fabricated live data |
| Architecture explorer | Clickable workflow with interchangeable compatible modules and D1/D2/D5 policy selectors | Backend validates compatibility and immutable configuration; validator cannot be disabled in normal experiments; display unsupported combinations |
| Causal graph | Separate interactive time-indexed domain graph | Node/edge details show mechanism, units, lag, observed/latent status, evidence and model version; no implication that software dependency arrows prove causality |
| Comparison dashboard | Filter by method, ablation, fault family/severity, cohort, seed, model and split | Paired recovery differences with intervals, recovery-time failures, comfort/EV burden, diagnostic confusion/calibration and cost-latency tradeoffs; show sample counts, missing outcomes and pooling rules |
| Preference interface | Natural-language input and editable interpreted contract | Clarifies ambiguity; displays hard/soft constraints and priorities; explicit confirmation before relaxing hard requirements; automatic execution only after validation |
| Workflow trace | Live/replay step graph with clickable nodes | Each node exposes sanitized input/output, evidence/tool references, timestamps, versions, errors, retries, validation and observed outcome; checkpoints resume without duplicate commands |
| Execution and results | Run selected validated plan in CityLearn | Show dispatch acknowledgement separately from observed success; verified recovery, unresolved failure, fallback and negotiated resolution have distinct reasons |
| Experiment laboratory | Select architectures, compatible ablations, scenario suites and experiment parameters | Backend schema validates horizons, splits/seeds, budgets, model settings, probe policy, tolerances and repeats; versioned queued jobs can stop/resume safely and export full manifests |
| Model settings | Configure LLM and Jev endpoints/models and point-specific modes | Backend-only credentials, connection/schema checks, model provenance, calibrated threshold version, timeout/fallback settings; changes create a new run configuration |

Comparison plots must expose denominator/cohort differences, including infeasible
and failed episodes. Support all valid configured ablations without implying that
every combinatorial mixture is scientifically interpretable. Start with core
single-factor comparisons, then selected interactions. Use server-computed metrics
and paired grouping; frontend filters do not silently recompute a different endpoint.

## Simulator and Twin comparison

The execution adapter controls the pinned CityLearn plant. Twin services use
separate instances/state snapshots and permitted observations. Show aligned
predicted-versus-observed trajectories, residuals and model versions; hypothetical
rollouts never mutate the plant. Test units/signs, warm-up, snapshot isolation,
action availability and clock alignment. Never claim an identical simulator clone
with privileged true parameters is a validated independent Twin.

## Operational and validation requirements

Use event streaming (SSE or WebSocket selected during implementation) for backend
progress, with polling/reconnect support and persisted traces. API commands require
idempotency and transactional job state; cancellation records a terminal status
without silently discarding metrics. Enforce separate runtime/evaluator storage
access and redact secrets. Test backend contracts, worker restarts, simulator
isolation and metric fixtures, plus an English/Persian end-to-end scenario from
request confirmation through validated execution and scored output. Visual QA
includes mobile layout, keyboard navigation and RTL charts/labels. Implementation
choices and dependency versions are verified when those tasks begin.
