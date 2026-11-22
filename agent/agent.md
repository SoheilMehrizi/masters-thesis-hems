# HEMS research project — contributor and agent context

Last updated: 2026-11-21. This file provides a portable handoff for collaborators
and coding agents. Read it before changing this repository. It summarizes the
current project; it does not resolve the open P0 research decisions.

All paths below are relative to the repository root. Project-specific workflow
scripts live in `agent/scripts/`; see `agent/README.md` for the tooling map.

## Research objective and status

**Causal Diagnosis and Digital-Twin-Guided Adaptation for Preference-Aware
Home Energy Management with LLM Agents.**

The proposed research investigates whether evidence-grounded diagnosis and
Digital Twin tests can select effective interventions faster and with fewer
constraint violations under changing preferences and operational degradation.
These are research questions, not demonstrated results.

**P0 design is complete**, confirmed on 2026-11-16. **Next task: P2.2,
implement and validate preference-drift scenarios.**
The [research specification](../docs/research/RESEARCH_SPECIFICATION.md) records confirmed
decisions separately from open questions. On 2026-11-16, the researcher confirmed
causal diagnosis and corrective intervention as the central contribution, Jev as
an optional later efficiency component, and one multi-device home with cooperating
agents as the initial scope. Efficiency should guide implementation without
presuming resource ceilings. The title above and a natural-language preference
interface were subsequently confirmed. Requests are translated into confirmed
hard constraints and soft priorities. For the first example, 23°C is the target
with a hard 22.5–23.5°C occupied-home band. Ask for a missing EV departure deadline
and confirm the charge target. Report infeasibility and request permission before
relaxing resident hard requirements; physical/equipment safety limits remain
enforced. Initial devices are HVAC, EV charging, PV, stationary battery and fixed
loads. Validated HVAC/EV scheduling may run automatically within unchanged
requirements. LLM agents interpret, diagnose and select interventions; a numerical
constrained optimizer computes schedules and an independent validator checks them.
An explicit Dynamic SCM with diagnostic tools and a frozen Reference Twin plus
versioned Operational Twin are confirmed. The default soft objective is electricity
cost, overridden by explicitly confirmed resident priorities; other outcomes are
reported separately. Battery scheduling within unchanged limits is now authorized
after independent validation (P04-D001). Operational Twin candidate fitting/testing
is automatic; promotion requires approval initially (P04-D002). Active probes need
an explicitly approved bounded policy, not yet numerically specified (P04-D003).
Executable contracts and numerical parameters remain validation artifacts.
P04-D004–D006 confirm receding-horizon/event-triggered execution, independently
validated deterministic fallback with explicit reporting, and bounded conditional
multi-step interventions with stepwise validation. P04-D007–D009 confirm linear/
piecewise-linear LP/MILP scheduling with independent validation, immediate scoring
of active-band violations without implicit grace, and interval monitoring with
event-triggered LLM diagnosis. The consolidated P0.4 interface/lifecycle/unit-time
contract was confirmed in P04-D010; exact schemas and numerical mappings remain
validation gates. P0.5 design is complete in docs/research/EVALUATION_SPECIFICATION.md.
P05-D001–D003 confirm verified recovery success rate as primary with violations/
overhead reported separately; four core methods (full, diagnosis-free LLM,
optimizer-only, rule-based HEMS); and no-SCM/no-Twin-ranking/passive-only/single-
action ablations. Probing remains conditional on bounded-policy approval.
P05-D004–D006 confirm adapted Bayesian-network and rule diagnostic baselines,
hierarchical core/topology comparisons supplementary, and separated development/
held-out evaluation with selected generalization cases. Detailed scoring,
statistical reporting and experiment manifests were subsequently confirmed in
P05-D007–D009: separate reactive/prevention suites, paired differences with 95%
intervals and pilot-selected repeats, and frozen manifests with complete run/
approval logs. P05-D010 records final endpoint/hypothesis/protocol approval;
P0.1–P0.5 design is complete. Pilot-selected numerical settings, source-specific
baseline fidelity, executable schemas and simulator audits remain mandatory gates.
On 2026-11-17, P05-D011 confirmed controlled comparisons of Gemini/GPT/Qwen-family
backbones and optional Jev module substitutions after the core works. Preserve
workflow, role/tool contracts, memory policy/initial eligible evidence and output
schema; generated memory, output values and closed-loop trajectories can differ.
Report recovery/quality together with cost and latency. Exact model versions,
replacement points, budgets and deployment/cost accounting remain to be frozen.
This clarification does not reopen P0 completion or start P1.4 automatically.
P0.1 was confirmed complete on 2026-11-16 (D017); P0.2 design is complete in
`docs/research/DEGRADATION_SPECIFICATION.md`.
The linked P0 companion specifications record agreed design and remaining
implementation/validation gates.
Initial P0.2 decisions: explicit confirmed preference updates (inferred changes
later); degradation coverage for HVAC, EV, stationary battery and PV from the
start; healthy/isolated cases followed by selected simultaneous and cascading
cases. Confirmed mechanisms include HVAC capacity, EV charging-power, battery
discharge-power and PV-output derating, plus battery energy-capacity and efficiency
losses. Begin with abrupt persistent cases, then selected gradual/temporary cases;
include recoverable and infeasible cases with matched controls. Numeric severities
remain deferred to validated pilots. Battery state/efficiency semantics are
confirmed in P02-D010: preserve kWh at
capacity-compatible onset states; derate both charging and discharging efficiency. Confirmed non-equipment coverage:
PV, outdoor-temperature and fixed-load forecast errors; Operational Twin thermal
and battery-efficiency mismatch; delayed/missing plan delivery and stale versions
with independent validation retained. See P02-D007–D012. Selected combinations are confirmed subject to simulator
validation. Pilot-based numeric selection and a frozen manifest remain mandatory
P2 gates. P0.3 design is recorded in docs/research/INFORMATION_ACCESS_SPECIFICATION.md.
P03-D001–D003 confirm evaluator-only hidden truth/future realizations; the initial
temperature, occupancy, EV/charge, battery-charge, power and execution-log channel
categories subject to validation; and exact approved measurements followed by
selected noise/missing-data/delay tests. P03-D004–D006 confirm a shared timestamped
evidence store with role-specific views, Twin state estimation from permitted
observations/history, and competing hypotheses, unknown outcomes and abstention.
P03-D007–D008 confirm declared future plans with clarification, current observations,
and bounded recent history plus logged bounded retrieval; numeric budgets require
pilots and freezing before comparison. P0.3 and P0.4 designs are complete;
the component contracts are recorded in docs/research/COMPONENT_CONTRACTS.md. Frozen
Reference Twin parameters are distinct from its observation-based state updates.
P1.1–P1.3 have saved validation evidence. The P0 review is complete; P1.4 is next;
it requires reproducing fixed annual equipment sizing, not just loading ratings.
The literature library covers 29 unique local articles and 293 visual evidence
views. A literature report being available does not complete a P0 decision.

Work task by task according to the researcher's instructions. Do not start later
implementation phases merely because they appear in the backlog. Record agreed
decisions, open questions, acceptance criteria, and evidence separately. Preserve
existing work and do not replace the research direction without discussion.

## Proposed research scope

- Preference-aware residential energy management, including cost, comfort, HVAC,
  PV, electrical storage, and the supplied EV extension where validated.
- Five degradation families: preference drift, forecast error, Twin model
  mismatch, equipment degradation, and scheduling/coordination failure. Include
  simultaneous and cascading causes in the intended benchmark.
- A frozen Reference Twin and a versioned Operational Twin, with synchronized
  permitted state/history, isolated hypothetical rollouts, and controlled
  calibration/rollback. Neither subsystem is implemented yet.
- A time-indexed hierarchical structural causal model (Dynamic SCM) for diagnosis,
  dependent cause beliefs, uncertainty, unknown causes, and abstention. Graphs,
  mechanisms, inference choices, priors, and thresholds still need specification.
- Typed, conditional intervention plans with structural validation, independent
  deterministic safety/authority checks, Twin evaluation, bounded diagnostic
  probes, staged execution, outcome verification, and replanning.
- Centralized, hierarchical, and decentralized LLM-agent architectures with
  comparable tool access and computational budgets. LLMs interpret preferences,
  assess evidence, and orchestrate tools; hard constraints require independent
  checks. DRL is a possible comparison, not the proposed primary controller.
- Candidate comparisons include rule-based control, MPC/MILP, direct LLM
  scheduling, adapted LA-UPAHEM and agentic HEMS, Bayesian/rule diagnosis,
  diagnosis-free planning, passive-only diagnosis, and single-action intervention.
  P0.5 confirms the core and adapted diagnostic baselines; additional named-paper
  reproductions remain candidates. Source-specific fidelity records are required.
- Intended evaluation includes diagnosis/calibration/abstention, recovery,
  violations, energy cost, comfort, unnecessary interventions, latency, tokens,
  and computational cost. Freeze splits, seeds, budgets, and protocols before
  final evaluation; distinguish evaluator-only truth from agent observations.

See `docs/planning/PROJECT_BACKLOG.md` for P0–P9 tasks and current acceptance criteria.
Do not invent numerical targets, causal identifiability claims, approved baseline
choices, or finalized scientific specifications that are not recorded there.

## Navigation and sources of truth

| Location | Purpose |
| --- | --- |
| `docs/site/index.html` | Main bilingual research proposal and navigation |
| `docs/planning/PROJECT_BACKLOG.md` | Versioned task scope, verified completion, open decisions |
| `docs/site/backlog.html` | Interactive tracker; browser progress is local only |
| `docs/site/literature/index.html` | Categorized article-analysis library |
| `docs/site/literature/research-map.html` | Proposed research roles and baseline recommendations |
| `research/literature/analyses/` | Reviewed JSON for article reports and project-role assessments |
| `research/literature/inventory.json` | Local article inventory and source locations |
| `configs/simulation/simulator.json` | Pinned simulator configuration |
| `reports/setup/setup_validation.md` | Saved P1.1–P1.3 evidence and limitations |
| `reports/setup/implementation_notes.md` | Setup provenance and troubleshooting |
| `README.md` | Setup, dashboard, export, and validation instructions |

The proposal includes historical alternatives and illustrative animations. Do
not treat it as proof of implementation or experimental performance. For actual
simulator behavior, inspect the pinned source, configuration, audits, and runs.
`docs/research/P0_IMPLEMENTATION_LITERATURE.md` contains historical triage; its original
missing-file notes are superseded by the current library inventory.

## Simulator contract and scientific boundaries

- CityLearn **3.2.0**, commit `fd86484b8b438f03eb40c3ec06dc90caa349842d`.
- Building `resstock-amy2018-2021-release-1-102040`, Alameda dataset; seed 2022.
- Python 3.11, local `.venv`; use its executable directly on Windows.
- Preserve recovered source files, model weights, original schemas, and hashes.
  Do not silently autosize, patch vendor source, or modify baseline parameters.
  Use explicit, separately recorded configurations for experiments.
- Original Alameda data, the recovered custom scenario, and frozen sizing
  scenario are distinct. The frozen scenario is not a calibrated Digital Twin.
- EV schedules and tariffs are synthetic. Calendar timezone and forecast
  issue-time availability remain unverified; do not claim leakage-free causal
  forecasting from the current setup.
- The LSTM history requires warm-up: steps 0–13 precede dynamic control at 14.
  Positive combined HVAC actions request heating; negative actions cooling.
  Use loaded action/observation names and units, not assumed positional mappings.
- A 48-transition winter smoke test is not seasonal reference reproduction or
  physical-model validation. No fault benchmark, optimized controller, Twin
  service, causal engine, or LLM-agent system is implemented yet.
- Dashboard/export tools execute bounded fixed-action runs. Save configurations,
  seeds, provenance, outputs, and limitations; never relabel supplied historical
  results as newly executed tests.

## Literature and website editing rules

- Keep the selected Technical Dashboard style and English/Persian toggle with
  one language visible by default. Maintain Persian direction and mobile layout.
- Base article claims on the supplied papers, with page citations and full
  bibliographies. Explicitly label reviewer analysis and project recommendations.
  Mark unstated hypotheses/questions as unstated instead of inventing them.
- Use original figures with captions and explanations. Report explicitly printed
  values only; do not estimate curves or error bars. Retain full-page source
  context when a reliable crop cannot be established. Do not claim unavailable
  supplements or cited papers were independently reviewed.
- Additional reports use canonical reviewed `article-*.json` files. The first
  two use their builders and `existing-roles.json`. Historical `author_group_*`,
  `author_twins_preferences_reports.py`, and `author_jev_reports.py` scripts can overwrite manual review
  corrections: do not rerun them without comparing and preserving those fixes.
- Rebuild generated reports through `agent/scripts/literature/build_literature_site.py`, rather
  than editing generated report HTML. Figure assets/manifest are prepared with
  `agent/scripts/literature/prepare_figure_views.py` when source assets change. Consult
  `docs/site/literature/README.md` for pipeline details.
- Rebuild the tracker from Markdown with `agent/scripts/backlog/build_backlog_page.py`.
  Browser checkboxes/notes do not update Markdown; export progress for handoff.
  Mark tasks complete only with the scoped work, relevant checks, and evidence.

## Working commands

Run from the repository root in PowerShell:

```powershell
# Simulator and UI checks (local recovered artifacts/dependencies required)
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\simulation\validate_setup.py

# Literature rebuild/check (requires pypdf and retained source assets)
.\.venv\Scripts\python.exe agent\scripts\literature\build_literature_site.py
.\.venv\Scripts\python.exe agent\scripts\literature\validate_literature_site.py

# Backlog regeneration
.\.venv\Scripts\python.exe agent\scripts\backlog\build_backlog_page.py

# Local documentation server; keep the terminal open
powershell -ExecutionPolicy Bypass -File agent\scripts\preview\serve_literature.ps1

# Optional simulator dashboard (requires environments/simulation/requirements-ui.lock)
powershell -ExecutionPolicy Bypass -File scripts\ui\start_dashboard.ps1
```

The documentation server binds to loopback port 8768. Main landing:
`http://127.0.0.1:8768/site/index.html`.
Run checks appropriate to the change and report actual outcomes and blockers.
Do not install or upgrade dependencies silently just to make a check pass.

## Sharing and reproducibility

Commit source, configuration, documentation, reviewed analysis, and required
local website assets. Do not commit environments, credentials, vendor clones,
recovered binary datasets, original ZIP packages, or experiment output folders.
These are excluded by `.gitignore`. Do not push or publish unless requested.

The source literature folder was supplied at
`A:\University\Master\3rd Semester\LLM Course\Working\Literature review`.
This is machine-specific; collaborators must supply their own authorized source
PDFs and update paths when regenerating assets. Website figure/page reproductions
are for local research; a local Git commit is not authorization to publish them.
Simulator recreation also needs the original archive under `exports/`; consult
`README.md`. A checkout alone does not include the recovered simulation data.

On handoff, report completed work, checks/evidence, unresolved decisions, and the
next task. **P0 design is complete. Next task: P1.4, reproduce and verify fixed
annual equipment sizing.** Preserve source artifacts and document comparison
against recovered reference ratings; loading the ratings alone is insufficient.

## Researcher update of 2026-11-20

The researcher approved D1 workflow routing, D2 diagnostic-tool selection and D5
intervention selection for separate LLM-only/Jev Replace/calibrated Cascade studies,
then a frozen selected combination on held-out episodes, after the core works.
The current RQ1–RQ5 mapping and mathematical endpoints are recorded in
`docs/proposals/RESEARCH_REVISIONS_EN.md` and `docs/research/METRICS_PROTOCOL.md`
(paths relative to the repository root). H2 now compares rule/Bayesian diagnosis;
H3 tests Twin ranking; H4 probing; H5 Jev quality/efficiency. Single-action tests
remain supplementary. The benchmark construction plan is in
`docs/research/BENCHMARK_DESIGN.md`; the bilingual React/FastAPI/PostgreSQL,
LangGraph/LangChain and Docker platform plan is in
`docs/research/PLATFORM_SPECIFICATION.md`. Computation stays in the backend.
English benchmark requests, one simulated home, physics-informed initial causal
graph and bounded simulated probes are agreed; numeric policies remain validation
gates. Only contribution, gap, question and hypothesis manuscript sections may be
revised. This is a documentation/design update, not implementation completion.
The next simulator task remains P1.4; proceed task by task.

## P1.4 completion — 2026-11-21

This update supersedes earlier next-task references to P1.4 above. The researcher
approved isolated NREL-PySAM 7.1.1.post1 installation. The unchanged original
annual sizing scripts reproduced all 21 device attributes and the complete
8,760-row building data exactly (22/22 comparisons). Nine seasonal/reset rating
checks passed. See `reports/setup/annual_sizing_validation.md` for evidence and
repeat commands. Sizing uses official seed 102040; episode resets use 2022.
P1.4 is complete; next is P1.5, synthetic EV schedules and tariff validation.
No P1.5 work was started. The frozen scenario remains a sizing reference, not
a physically calibrated Twin.

## P1.5 completion — 2026-11-21

This update supersedes earlier next-task references. P1.5 is complete with
11/11 executable checks: all 8,760 synthetic input rows and nine 72-transition
policy/window runs. Maximum and off-peak charging met 18/18 checked departures;
zero-charge controls met 0/9. See `reports/setup/ev_tariff_validation.md` and
`scripts/simulation/validate_ev_tariff.py`. Runtime arrival SOC is 30%, but an
episode starting already connected uses initial SOC 25%. Dataset labels 1–24
are mapped by `% 24`; civil timezone and interval-start/end interpretation remain
unverified. Tariff forecasts use +6/+12/+24-row lookups clamped at year end.
No source/data/scenario parameters changed. These are sampled dynamic witnesses,
not full-year closed-loop feasibility or an optimized controller. Next: P1.6.

## P1.6 completion — 2026-11-21

This update supersedes earlier next-task references. P1.6 is complete: 12/12
cases across custom/frozen scenarios, 24 episodes, 840 transitions. All 44 custom
and 35 frozen observation channels were checked, with no bounds violations.
Same-instance explicit seed-2022 reset replay was exact; thermal arrays, LSTM
buffer and recurrent tensors reset correctly. First prediction occurs at local
step 13 after buffer filling, but HVAC command control begins at 14. Retain the
0–13 HVAC warm-up exclusion; EV/battery actions are already active then.
See `reports/setup/episode_contract_validation.md` and the executable
`scripts/simulation/validate_episode_contract.py`. No vendor/configuration changes
were made. Scope is fixed hourly flat-interface windows, not arbitrary windows
or full-year determinism. Next task: P1.7 thermal-response reference reproduction.

## P1.7 completion — 2026-11-22

P1.7 reproduced retained winter/summer maxima exactly: 6.253870010375977 and
8.733892440795898 degrees C. Ten checks passed across six 72-transition runs.
See `reports/setup/seasonal_response_validation.md`. Original full trajectories
are absent; only retained maxima and direction are historically compared.
No physical calibration is claimed. Next task is P1.8, superseding prior pointers.

## P1.8 completion — 2026-11-22

Six nominal grid-connected device/accounting cases passed, 432 transitions.
See `reports/setup/energy_balance_validation.md` for scope, tolerances and
exclusions. Battery transfer, EV charger conversion, PV scaling and AC-bus
balance pass across both scenarios and three seasonal windows. Standby/aging
laws, outages and faults are not independently validated by these checks.
Next is P1.9; this supersedes earlier next-task pointers.

## P1.9 completion — 2026-11-22

P1.9 and M1 are complete for the documented simulator scope. Six cases passed
across 18 runs and 864 transitions. Same-seed logs, community exports and KPI
exports matched. Control energy and cost totals reconcile. At termination use
the native interval export for the final net-energy value. See
`reports/setup/run_kpi_validation.md`. Next is P2.1.

## P2.1 completion — 2026-11-22

Two nominal development fixtures passed across 288 transitions with exact
replay. See `reports/setup/healthy_reference_validation.md`. Fixture commands
exercise devices without assigning feasibility or control-success labels.
Next is P2.2.
