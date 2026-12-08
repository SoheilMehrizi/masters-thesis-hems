# HEMS research project — contributor and agent context

Last updated 2026-11-30. Read this file before changing the repository.

- [Project handoff](PROJECT_HANDOFF.md) describes the research, implementation, verified results and current blockers.
- [Completed tasks](COMPLETED_TASKS.md) links all 82 completed backlog items to their evidence.
- [Remaining tasks](REMAINING_TASKS.md) specifies deliverables and acceptance evidence for all 26 open items.
- [User manual](USER_MANUAL.md) explains how to run the dashboard and reproduce the available experiments.

All paths below are relative to the repository root. Project-specific workflow
scripts live in `agent/scripts/`; see `agent/README.md` for the tooling map.

## Research objective and status

**Causal Diagnosis and Digital-Twin-Guided Adaptation for Preference-Aware
Home Energy Management with LLM Agents.**

The proposed research investigates whether evidence-grounded diagnosis and
Digital Twin tests can select effective interventions faster and with fewer
constraint violations under changing preferences and operational degradation.
These are research questions, not demonstrated results.

**P0 design is complete**, confirmed on 2026-11-16. **Status (2026-12-07): P1–P7 are done except the
dashboard tasks P7.19/P7.20 (excluded for now); the P8 experiments are run.** The held-out confirmatory
test, follow-up studies, Jev (H5), comfort handler, Kalman filter + uncertainty margin and the P8.11
backbone comparison are reported in
[campaign_v3_results_report.md](../reports/experiments/campaign_v3_results_report.md) and
`notebooks/HEMS_Final_Results.ipynb` (built by [scripts/notebook](../scripts/notebook/README.md)). Open: P9 (paper and reproducibility package); P8 is closed (P8.15 scoped: language interface end-to-end and prevention out of scope).

**Freeze register.** Held-out data are touched only under a committed, hash-checked freeze in
`configs/simulation/`. Do not edit a file listed in an *active* freeze. A *closed* freeze has finished
and its results are committed; later code changes (the merge of `remedy-realistic`, 2026-12-07, changed
`home_runtime.py`, `agent_workflow.py` and `filter_freeze.py`) make it fail its hash check on purpose,
so its runner refuses to rerun. Reproducing a closed study exactly means checking out its `code_commit`.

| Freeze | Study | Held-out seeds | State |
|---|---|---|---|
| `protocol_freeze_v1` | H1–H4 confirmatory test | 2022/2023 | active (its files are unchanged) |
| `jev_freeze_v1` | H5, Jev at D1 | 2024/2025 | closed |
| `backbone_freeze_v1` + `backbone_amendment1` | P8.11 backbones | 2024/2025 | closed |
| `handler_freeze_v1` | comfort handler | 2024/2025 | closed |
| `filter_freeze_v1` | Kalman filter alone | 2026/2027 | closed |
| `filter_freeze_v2` | Kalman filter + margin | 2028/2029 | closed (validates now; keep its files unchanged) |
| `replay_freeze_v1` | P8.14 replay on the test windows | 2022 (protocol seed) | closed (validates now; keep its files unchanged) |

Seeds 2022–2029 on the test windows are used; a new held-out test needs new seeds and a new freeze.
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
P1–P6 have saved evidence at the scopes recorded in the completed-task register. M4 is complete for development.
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
  calibration/rollback. Both Twins are implemented at development scope.
- A time-indexed hierarchical structural causal model (Dynamic SCM) for diagnosis,
  dependent cause beliefs, uncertainty, unknown causes, and abstention. The graph,
  mechanisms and joint filter are implemented. Runtime calibration and decision
  thresholds remain open.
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
- EV schedules and tariffs are synthetic. Forecast issue-time eligibility is
  checked for the development generator and public projection. Civil-clock
  mapping and other forecast producers require separate validation.
- The LSTM history requires warm-up: steps 0–13 precede dynamic control at 14.
  Positive combined HVAC actions request heating; negative actions cooling.
  Use loaded action/observation names and units, not assumed positional mappings.
- The simulator foundation includes seasonal reference and bounded physical
  checks. The later development benchmark, controllers, Twins and inference
  are implemented at the scopes listed in the handoff. The full agent workflow
  and final experiments remain pending.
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

When handing off, report completed work, validation, open decisions and the next
task. Preserve the pinned source artifacts and original evidence.

## Historical development log

The entries below preserve decisions and task transitions as recorded on their
dates. Use the handoff and remaining-task register for the current work order.

### Researcher update of 2026-11-20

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

## P2.2 completion — 2026-11-22

Two confirmed preference update fixtures passed with exact matched plant traces.
See `reports/setup/preference_drift_validation.md`. The earlier EV deadline is
a scoring overlay on the unchanged plug schedule. Feasibility remains a later
gate. Next is P2.3.

## P2.3 completion — 2026-11-22

PV, outdoor-temperature and fixed-load forecast fixtures passed issue-time and
isolation checks. Forecasts use completed measurement rows only and never use
the recovered forecast columns. Future controller access remains a separate
audit. See `reports/setup/forecast_error_validation.md`. Next is P2.4.

## P2 development update — 2026-11-22

P2.4–P2.6 pass for development cases. All three simultaneous pairs pass.
P2.7–P2.15 remain open. See `reports/setup/p2_development_status.md` for
evidence and the remaining integration, review and benchmark freeze gates.

P2.7, P2.8 and P2.11 passed development validation. The cascade is scoped to
a 24-hour, one-charger pilot under a settled-load guard. P2 remains open for
access isolation, source rights, human annotation review, feasibility cohorts,
split freeze and the integrated package.

P2.9 also passed paired fixture and trusted public-only worker validation.
The open P2 items are P2.10 and P2.12–P2.15.

P2.10 is complete for the reference-only benchmark scope. The artifact and
rights audit is `docs/research/BENCHMARK_SOURCE_AUDIT_V1.md`. External sources
remain outside the package. Next is P2.12, with human request review pending.

On 2026-11-23 the researcher approved all six P2.12 interpretations. The
ledger has no disagreements. P2.13 has two nominal winter recovery witnesses
under provisional three-step verification. Prevention and cohort freeze remain
open. See `reports/setup/recovery_witness_validation.md`.

P2.13 completed on 2026-11-23 for the frozen development cohorts. See
`reports/setup/cohort_witness_validation.md`. Exposed draft calibration and
test windows were replaced and recorded. P2.14 final split review remains open.

P2.14 completed on 2026-11-23. The researcher approved the four-window
development split and reserved heating-derating/PV-overforecast recipe.
See `reports/setup/benchmark_split_review.md`. Next is P2.15.

P2.15 and M2 completed on 2026-11-23 for the local development benchmark.
See `reports/setup/benchmark_package_validation.md` for the verified archive,
scorer and replay evidence. Final held-out evaluation and public release are
separate gates. Next is P3.1.

P3.1 completed on 2026-11-23. The rule-based controller ran six development
fixtures, with one exact replay. Five EV deadlines were met. Both comfort-based
cohort endpoints failed. See `reports/setup/rule_based_validation.md` for the
controller rules, verification and limits. Next is P3.2.

P3.2 is complete for development. The researcher approved the hourly,
cost-minimizing MILP structure on 2026-11-23. The EV-only pilot replayed
exactly. The thermal fit and separate calibration audit did not produce
reliable comfort predictions. Final comparative HVAC runs require a validated
replacement. See `docs/research/MPC_MILP_FORMULATION.md`. Next is P3.3.

P3.3 is complete for development. The scripted-provider CityLearn fixture,
rejection checks and live GapGPT Responses smoke test passed. See
`docs/research/DIRECT_LLM_SCHEDULING.md`. The live closed-loop comparison
remains P8.7. Next is P3.4.

P3.4 is complete for development. On 2026-11-24 the researcher approved
the supplementary HVAC and stationary-battery comparison. Matched tests
verified actor transfer after the confirmed temperature update. Neither
pilot budget improved revised-band comfort. See
`docs/research/LA_UPAHEM_ADAPTATION.md`. Next is P3.5.

P3.5 is complete for development. The researcher approved a supplementary
EV-only adaptation of El Makroum's orchestrator, price-window tool and
specialist on 2026-11-24. The scripted-provider pilot reached 81.83% departure
SOC against 80%. See `docs/research/EL_MAKROUM_ADAPTATION.md` for fidelity
limits. Next is P3.6.

P3.6 is complete for development. Sixteen matched EV runs met their 80%
targets. In four matched thermal evaluation runs, neither the rule-based
controller nor adapted SAC maintained the comfort band. LLM workflow
pilots used scripted replies. See `reports/setup/healthy_baseline_evaluation.md`.
Next is P3.7.

P3.7 and M3 are complete for development as of 2026-11-24. The baseline
register in `docs/research/BASELINE_FIDELITY.md` records shared comparisons,
budgets, evidence limits and reproduction commands. Final model runs and
frozen experiment budgets remain P8 gates. Next is P4.1.

P4.1 completed on 2026-11-24. The frozen Reference Twin loads an isolated
LSTM and pinned nominal equipment parameters. Eleven checks passed, including
first-window parity and abstention with incomplete thermal measurements.
See `reports/setup/reference_twin_validation.md`. Next is P4.2.

P4.2 completed on 2026-11-24. The Operational Twin stores digest-addressed
candidate versions and evaluates thermal response and battery conversion
in isolation. Nominal parameters remain active. See
`reports/setup/operational_twin_validation.md`. Next is P4.3.

P4.3 completed on 2026-11-24. Both Twins consume the same bounded,
timestamped controller evidence. Forecasts remain distinct from measured
history. Missing thermal inputs still cause abstention. See
`reports/setup/twin_synchronization_validation.md`. Next is P4.4.

P4.4 completed on 2026-11-24. Versioned prediction records and signed
residuals preserve issue, target and observation timing. Missing and
unsupported inputs retain explicit statuses. See
`reports/setup/twin_residual_validation.md`. Next is P4.5.

P4.5 completed on 2026-11-24. Both Twins can evaluate bounded branches with
the same starting snapshot, without changing plant or active version.
Battery witnesses matched CityLearn. Complete thermal rollouts still
require more eligible inputs. See `reports/setup/twin_rollout_validation.md`.
Next is P4.6.

P4.6 completed for development on 2026-11-24. A disposable registry
verified thermal fitting, disjoint validation, authorized promotion and
rollback. No project model was promoted. See
`reports/setup/twin_calibration_validation.md`. Next is P4.7.

P4.7 and P4 completed for development on 2026-11-24. Four matched runs
separated battery equipment loss from Operational Twin efficiency mismatch.
Private label changes left the public worker result unchanged. See
`reports/setup/twin_separation_validation.md`. M4 remains open through P5.
Next is P5.1.

P5.1 completed on 2026-11-24. The time-indexed graph specifies separate
plant, prediction, measurement and execution paths with private evaluator
truth at a sink. See `docs/research/DYNAMIC_CAUSAL_GRAPH.md`.
Next is P5.2.

P5.2 completed on 2026-11-24. The mechanism specification records plant
assignments, latent states, timestamped evidence and the intervention scope.
See `docs/research/DYNAMIC_SCM_MECHANISMS.md`. Next is P5.3.

P5.3 is complete for development. The researcher approved the exact
joint-state filter on 2026-11-24. Eleven synthetic arithmetic checks
passed. See `docs/research/DYNAMIC_SCM_INFERENCE.md`. Next is P5.4.

P5.4 completed for development on 2026-11-24. Evidence likelihood blocks,
joint priors and split-based calibration are documented in
`docs/research/DYNAMIC_SCM_CALIBRATION.md`. The weather-only fit failed
to transfer under a balanced prior and was not adopted. Next is P5.5.

P5.5 completed for development on 2026-11-24. The dependent inference API
binds context-specific transitions and one joint evidence block to each
cutoff, prevents reuse of public evidence sources, and reports joint,
marginal and unmodeled mass. Five validation check groups passed. The
probability parameters in the validation are synthetic. See
`docs/research/DYNAMIC_SCM_DEPENDENT_INFERENCE.md`. Next is P5.6.

On 2026-11-24 the completed-task audit rechecked P0.1–P5.5 and fixed
observation timing, split row validation, scheduling fallback, and
joint-belief support and provenance defects. See
`reports/setup/completed_task_audit.md` for local test results and open
research validation. P5.6 remains next.

Phase 5 and 6 development work now includes diagnosis dispositions,
test-value calculation, conditional plan and dispatch checks, and expected
and robust ranking. The researcher approved comfort and deadline priority
and bounded isolated simulation probes. See
`reports/setup/p5_p6_development_progress.md` for the tested scope and
remaining integration and calibration work.

P5.6 and P5.10 are complete for the matched EV development scope. See
`reports/setup/causal_decision_validation.json`. Both P5 and P6 task lists are
complete at development scope. P7.1 is next.

P7.1 and P7.21 are complete for development. The dashboard exposes scripted
coordination replay. [Phase 7 status](../reports/setup/phase7_development_progress.md)
records the remaining service and platform acceptance work.
