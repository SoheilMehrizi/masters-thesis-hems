# Phase 7 development status

2026-11-28 follow-up: [contract repair audit](phase5_6_7_issue_audit.md)
records provider-error containment and stricter Jev split/provenance checks.
P7.9, P7.19 and P7.20 remain open; no real Jev gates or final comparisons
were created by these repairs.

## Shared contracts

The first contract version defines public fixed-evidence snapshots,
D1/D2/D5 candidate IDs, role permissions, request-bound model choices
and bounded model-call budgets. Providers implement an injected
prompt/request interface. The existing [model settings](../../configs/simulation/gapgpt_model.json)
remain backend configuration. Local project credentials are loaded by the
model adapter and do not enter the coordination traces.

The scripts compare centralized coordination, hierarchical specialization
and bounded peer agreement on the same EV fixture. A chosen ID becomes a
proposal and then goes through the existing independent schedule and
authority validator. Tests cover role and field rejection, stale request IDs,
missing providers, timeout, malformed output, peer disagreement and authority
revocation. The dashboard displays those fixed-evidence runs and exports the
trace JSON. It performs no device dispatch for these runs.

The shared D1/D2/D5 strategy adapter implements LLM-only, Replace and
Cascade selection over offered IDs. Fixture tests exercise versioned
thresholds and deferral to the LLM. A live Jev provider, eligible
development traces, fitted point gates and matched calibration remain
open. The topology prototypes also need shared SCM and Twin service
integration, real observed outcomes and complete cost accounting.

## Infrastructure decision

Defer Redis, pgvector and Chroma at this stage. The current executable
workflow processes a bounded local request and stores its evidence as
files. The Streamlit simulator serializes local runs to protect the
process-wide RNG. This workload provides no measured demand for a
distributed cache or semantic retrieval. PostgreSQL remains the planned
authority for production run manifests and job state. Revisit Redis if
worker contention or event fan-out becomes a measured bottleneck. Revisit
pgvector if a retrieval experiment demonstrates value beyond structured
queries. Version any future cache keys by model, policy, contract,
evidence cutoff and eligible data scope.

## Verified runtime and platform

| Task | Verified development scope |
| --- | --- |
| P7.2–P7.4 | All three topologies orchestrate the same isolated, confirmed EV intervention. The optimizer passes its proposal through the independent dispatch gate. All three start at the same public state and verify the same settled EV state. Decentralized peers use one bounded round and disagreement triggers fallback. |
| P7.6 | Ten failure fixtures cover provider timeout, malformed answers, disagreement, revoked authority, missing provider, no delivery, a lost acknowledgement after execution, stale evidence, invalid schedule and diagnostic abstention. None reports observed recovery. |
| P7.7 | The matched trace uses a common usage schema for budget limits, model and tool counts, provider and solver time, tokens, cost, delivery retries and training time. Unavailable values remain null. Failed runs are retained. |
| P7.8 | Typed LLM-only, Replace and Cascade adapters record the point, offered IDs, model/gate outcome, abstention and fallback. Tests reject out-of-set choices at D1, D2 and D5. Live Jev and calibrated gates remain separate work. |
| P7.10 | FastAPI accepts authenticated typed manifests. PostgreSQL enforces immutability and idempotency. The tested runtime database principal cannot read the private evaluator schema. A real queued worker ran and verified CityLearn. |
| P7.13 | The locked React build supports English desktop and Persian right-to-left layout. The browser fixture verifies a successful English run and authority rejection in Persian at mobile width. |
| P7.17 | Streamlit runs and exports the validated EV workflow. The trace identifies the observed and predicted EV energy at the same boundary and records the thermal Twin's unavailable prediction separately. |
| P7.18 | The development lab provides queued and running cancellation, persisted manifests and result export. Expired leases can be reclaimed. Updates from stale or cancelled attempts are rejected. |

[Simulator runtime receipt](coordination_runtime_validation.json)

The FastAPI/PostgreSQL integration check passed role separation, manifest
immutability, repeated submission, queued and running cancellation,
worker restart leases, and the real EV result. The headless Chrome check
passed the English successful run and the Persian revoked-authority run
at mobile width. The main repository suite passed 19 tests.

## Phase 7 follow-up verification

| Task | Verified development scope |
| --- | --- |
| P7.5 | All three topologies use the same typed public snapshot boundary for SCM queries, Reference and Operational Twin prediction, and a bounded idle-battery rollout. Episode, cutoff and evidence bindings are checked. CityLearn and MPC separately verify EV charging. |
| P7.11 | LangGraph saves the authorization pause and result in persistent SQLite with PostgreSQL authoritative for jobs and attempt leases. LangChain adapters wrap simulator execution and the optional model. Duplicate submissions and stale worker results are fenced. One worker is supported per stack. |
| P7.12 | The pulled PostgreSQL 16.8 Alpine image, pinned Node and Python bases, and locked CPU simulator dependencies passed clean Compose startup. Provisioning applied the migration with a restricted runtime role. React assets loaded, the worker restarted with a paused job, and the resumed run verified the EV target. |
| P7.14 | The lab graphs eligible CityLearn signal history with a timestamped table, separates measured SOC from nominal-capacity energy estimates, and displays Twin prediction, residual and missingness records. Fixed load and PV remain unavailable in this fixture's public interface. |
| P7.15 | The workflow trace links actual decision events in execution order. A separate causal explorer shows variables, edge mechanisms and their evidence. The single-action ablation restricts the D5 candidate set. The backend rejects combining it with injected disagreement. |
| P7.16 | English and Persian preferences can be interpreted, edited and confirmed. Ambiguous input prompts for clarification and relaxation requires explicit consent. Only validated commands enter simulated dispatch. The trace retains eligible choices, evidence bindings, acknowledgements and observed verification. |
| P7.22 | English and Persian browser journeys verified successful CityLearn runs, rejected unapproved relaxation and revoked authority, and checked saved-run reload, approval resumption, backend scoring, manifest immutability and evaluator-role isolation. |

The fixture uses CityLearn steps 0–18 with an intervention at step 17.
The test window stays reserved. The live Qwen connectivity and structured
response check returned `ready` for the saved GapGPT Qwen 3.6 profile.
Queued provider failure and fallback are exercised with controlled test
responses. This is a connectivity and transport check. Closed-loop
live-model comparisons remain part of the experimental evaluation.

## Acceptance still open

- **P7.9** has a calibration command that selects each D1, D2 and D5
  threshold on fit traces and checks it once on the disjoint calibration
  split. Synthetic inputs exercised the selection algorithm. A versioned
  Jev model and independently labeled routine, ambiguous and error-recovery
  traces are required to freeze a real gate.
- **P7.19** has a filtered EV fixture count panel. The full comparison
  still requires matched backend cohorts for paired intervals, comfort,
  recovery, calibration, energy and overhead.
- **P7.20** has immutable GapGPT profiles, backend-only credentials, a
  synthetic live schema check, a bounded timeout and a hold fallback. The
  Jev endpoint, exact model and frozen threshold versions are still pending.

## Run locally

See the [current dashboard manual and specifications](../../agent/USER_MANUAL.md).

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests/simulation -p test_agent_workflow.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_ui.py -v
.\.venv\Scripts\python.exe scripts/simulation/validate_coordination_runtime.py
powershell -ExecutionPolicy Bypass -File scripts/simulation/validate_platform_queue.ps1
powershell -ExecutionPolicy Bypass -File scripts/simulation/validate_platform_compose.ps1
~~~

## Dashboard integration update — 2026-11-26

The React dashboard now uses a shared API client, authenticated streaming job
snapshots, persisted run listing, backend manifest validation, manifest export,
and backend model-profile inspection. The uploaded house illustration is bundled
in the Docker web image. Displayed house channels use selected-run observations;
missing channels remain unavailable. Streaming snapshots are job notifications,
not interval sensor events, and reconnect reads the latest persisted state.

The pinned Compose build and existing startup/approval/worker-restart/CityLearn
EV test passed after these backend changes. The test script also checks the
house asset, run list, validation, manifest export and terminal event stream.
Full prototype visual parity, interval-level simulator streaming, general
multi-device experiment orchestration and full paired scientific comparisons
remain incomplete. No P8 acceptance gate is closed by these changes.

## Dashboard redesign and scenario sweep — 2026-11-26

Replaced the mixed stylesheet with the supplied prototype tokens and layout.
Added distinct hash-routed screens, active navigation, a live overview with
house/KPI/chart/activity cards, separate preference/settings pages, and a
backend scenario catalogue. Browser inspection checked English light and
Persian dark screens and navigation. This is not complete prototype parity.

All 43 scripted EV combinations completed: 11 conditions × three topologies
and ten valid single-action conditions. Healthy cases verified; injected
faults other than topology-dependent disagreement returned explicit fallback.
Manifest exports, invalid combinations, preference previews, graph and cohort
routes passed. Evidence: `dashboard_scenario_validation.json`. These jobs are
development fixture runs, not full benchmark experiments. Weather overrides,
device-derating execution, full baseline comparisons and continuous sensor
streaming remain unavailable. Responsive and full authenticated UI journeys
still need dedicated verification after the route redesign.
