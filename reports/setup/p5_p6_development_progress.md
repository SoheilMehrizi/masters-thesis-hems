# Phase 5 and 6 development progress

2026-11-28 follow-up: [contract repair audit](phase5_6_7_issue_audit.md)
records calibration-label validation and a persisted inter-step timing fence.
The [remaining-task register](../../agent/REMAINING_TASKS.md) lists outstanding
general calibration and integration gates separately from fixture completion.

The diagnostic disposition adapter preserves the underlying joint belief.
It aggregates regimes with the same cause set and treats unmodeled mass
as a separate assignment. Missing, unsupported and inconsistent evidence
produce explicit abstentions. Policies are bound to a parameter ID and
declared calibrated contexts. The test thresholds are synthetic fixtures.
Runtime threshold selection still needs development risk and coverage data.

The finite test-value function compares expected decision loss with
passive loss and subtracts explicit cost and risk burden. The test covers
informative, uninformative and unsupported evidence models. Simulator
likelihoods and paired test outcomes are still required.

## Identifiability audit

| Competing explanations | Available evidence and conclusion | Separating evidence to validate |
| --- | --- | --- |
| Healthy battery, physical efficiency loss, model efficiency mismatch, both | The matched factorial gives residuals near zero for healthy and simultaneous cases. The single-cause residuals have opposite signs of about 0.0926 kWh. The transfer witness is evaluator-only, so this distinction does not carry over to the runtime battery view. | Independently measured terminal transfer, synchronized stored energy and explicit prediction version. Even with those readings, known co-occurrence must remain in the catalog. |
| HVAC capacity loss mediated through shared service versus an EV charger limit | An EV shortfall can arise downstream of HVAC load under the shared-service guard. It does not establish a charger fault. | Matched authorized command, measured EV charging and local service headroom. Compare interventions on the two mechanisms separately. |
| Weather forecast modification versus equipment degradation | The public issue-time rule distinguishes modifications of the declared Alameda forecast algorithm. A settled discrepancy alone does not distinguish either explanation across producers. | Source/version-specific forecast records and independent equipment response observations. Decline diagnoses outside calibrated contexts. |

Sources: [battery factorial](twin_separation_validation.md), [shared-service pilot](shared_service_probe.json), [forecast pilot](scm_likelihood_pilot.json).

Conditional intervention plans have an episode, preference version,
evidence identifier, issue and expiration boundaries and forward-only
branches. The dispatch check runs the existing independent schedule
validator and checks current actuator permissions. This development
contract still needs integration with Twin evaluation and staged execution.

The researcher approved prioritizing comfort and deadlines before energy
cost. The development implementation compares the expected or worst
supported outcome lexicographically by deadline shortfall, comfort
degree-hours and energy cost after excluding inadmissible candidates.
Tests cover disagreement between expected and robust ranking and
exclusion for lack of admissibility.

The researcher approved one diagnostic action for one interval on an
isolated CityLearn copy, subject to independent validation. The EV-only
development witness ran passive and probe branches from identical reset
histories. Charger use was 0 and 0.588235 kWh respectively. A revoked
authority case performed zero transitions, and the authorized branch
replayed exactly. [Probe receipt](isolated_probe_validation.json)

The matched Twin candidate adapter evaluated battery and thermal
requirements under the nominal and candidate versions. The battery
branch was supported and missing thermal forecasts explicitly withheld
support from the thermal branch. [Rollout receipt](twin_rollout_validation.json)

The durable SQLite dispatcher binds commands to the immutable plan,
request and stable episode, plan and step IDs. A lost acknowledgement
requires reconciliation and retains the original claim across restart.
Staged execution traverses only verified or failed branches. The
observation check tests the comfort band and any EV deadline at the
settled boundary. A terminal `replan` result requests a fresh plan.
The integrated agent workflow still needs to supply the next plan.

The categorical rule and Bayesian baseline pilot used the same public
issue-time weather signature and fixed cutoff. The conditional
probabilities were fitted on winter with one smoothing pseudocount per
outcome. Spring calibration contained eight matched forecast pairs. The
rule classified all 16 fixture labels and the Bayesian Brier score was
0.0100 against 0.25 prior-only. This verifies one known forecast
generator. Calibration for unknown and concurrent faults, diagnostic
baselines beyond this signature, and deployment policy selection remain
open. [Baseline receipt](diagnosis_baseline_validation.json)

## Accepted development scope

| Task | Scope and evidence |
| --- | --- |
| P5.9 | Compared passive and active branches for nominal and 50% derated EV charging. The public settled meter changed by 0.588 and 0.294 kWh respectively with other loads fixed. The finite decision-value example accounts for declared cost and risk and prefers passive observation when there is no information gain. The result applies to the matched isolated fixture. [Receipt](isolated_probe_validation.json) |
| P6.1 | Typed operation catalogue for rescheduling, clarification and inactive Twin candidate preparation. Each entry names authority, preconditions and side effects. |
| P6.2–P6.3 | JSON-compatible plan and typed decoder, forward branches and explicit verification, escalation and replanning terminals, binding to the active contract and evidence, expiry and structural rejection. |
| P6.4 | Reused the independent numerical validator and added current actuator permission checks. Invalid schedules and revoked authority are contained, with explicit reasons and no send. |
| P6.5 | Matched candidate evaluation using one public snapshot with explicit Operational versions. Exclude unsupported branches and score admitted models using an explicit outcome function. The battery reserve witness passed and the unsupported thermal candidate was excluded. [Rollout receipt](twin_rollout_validation.json) |
| P6.7 | Exercised the approved one-interval EV-only probe on isolated CityLearn instances, including cancellation and denied authority. No active environment or device was controlled. [Receipt](isolated_probe_validation.json) |
| P6.8 | Verified two-stage resumption across restart, duplicate suppression after lost acknowledgement, rejection of changed requests/plans, observed EV verification, and a terminal replan signal. [Contract checks](../../tests/simulation/test_diagnosis_intervention.py) |

The dashboard displays versioned causal graph metadata without private
evaluator nodes. It exposes units on physical quantities, mechanisms,
conditions, phase and lag. The settled-meter and EV-delivery edges link
to validation receipts, with uncertainty explicitly limited to their
fixture scopes. Other edges are marked unquantified.

The diagnostic baselines implement the shared rule and Bayesian
comparison interface from the [evaluation specification](../../docs/research/EVALUATION_SPECIFICATION.md).
The rule maps eligible public signatures to supported labels and defers
on conflicting rule triggers. The Bayesian baseline uses a state-to-evidence
network with smoothed categorical conditional tables. Shared-source
features require one grouped signature before scoring. These are
development implementations with a validated weather fixture.

The intervention selector uses one independently admitted candidate set.
Diagnosis-free uses a fixed prior, no-Twin-ranking uses the frozen
candidate order, and single-action filters multi-operation candidates.
Passive-only blocks active probe execution in the isolated paired
fixture. The implementation and fixtures close the development baseline
task. Closed-loop comparison belongs to P8.

## P5.6 and P5.10 completion at development scope

The causal-decision validation uses the frozen winter fit, spring
calibration and summer development windows, with both seeds within
each physical group. The passive and active branches share their
opening public state. The outcome is the difference in the public
settled meter reading. The autumn test window stays reserved.

P5.6 fits categorical likelihoods on winter for nominal charging,
50% charger derating and one out-of-catalog delivery fault. The latter is
an evaluator-only attenuation of the validated command. Its attenuation
changes across windows. The joint catalogue identifies that band as a
supported unknown class. Inference receives matched meter observations
and opaque record IDs. Other mechanisms that produce the same signature
remain confounded.

The grouped selection grid was 0.50, 0.55, 0.59, 0.65 and 0.75 under
zero observed classification errors and two groups of correct support
per class. A minimum winning margin of 0.10 was declared for this
fixture. The selected floor was 0.59. The spring and summer development
groups jointly selected it and yielded 12 correct decisions from 12
eligible cases. Missing evidence and a tied out-of-support signature
abstained. These are development selection results. The small dataset
does not establish a transferable diagnostic threshold or a zero
population error rate.

P5.10 fits the nominal and derated intervention effects on winter,
calibrates a maximum absolute error envelope on spring, and checks
summer without refitting. Four summer effect checks fell inside the
envelope. The multiclass Brier score was 0.0800 against a balanced
prior-only score of 0.2222. The observed fixture accuracy exceeded the
winning posterior mass, so this remains an underconfident, sparse
fixture result. The interval radius is an empirical error envelope
with a numerical tolerance. It is not a population coverage estimate.
The one-step regime is constant by construction. Unsupported production
contexts, multi-step dynamics, simultaneous faults and thermal edges
require separate evidence before final experiments.

[Causal decision and prediction receipt](causal_decision_validation.json)

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests/simulation -p test_diagnosis_intervention.py -v
.\.venv\Scripts\python.exe scripts/simulation/validate_isolated_probe.py
.\.venv\Scripts\python.exe scripts/simulation/validate_twin_rollouts.py
.\.venv\Scripts\python.exe scripts/simulation/validate_diagnosis_baselines.py
.\.venv\Scripts\python.exe scripts/simulation/validate_causal_decisions.py
~~~
