# Executable benchmark for preference conditioned HEMS recovery

Design revision: 2026-11-20. Working name: **HEMS Recovery Benchmark**. This is
a construction specification; no dataset has yet been generated or validated.
English requests only; the application interface remains English/Persian.

## Availability assessment

A targeted primary-source search on 2026-11-20 found relevant resources, but did
not identify a verified drop-in benchmark covering the complete requested task.
This is a scoped search conclusion, not proof of universal absence. Search groups
included natural-language HEMS preferences and constraints, smart-home instruction
and anomaly benchmarks, building FDD datasets, and CityLearn/BOPTEST control.

| Resource and primary source | Established coverage | Use and remaining gap for this study |
| --- | --- | --- |
| [HomeBench, ACL 2025](https://aclanthology.org/2025.acl-long.597/); [author repository](https://github.com/BITHLP/HomeBench) | Valid/invalid single- and multi-device instructions; code and dataset locations | Useful instruction taxonomy. Not evidence of coupled energy dynamics or verified recovery after cross-layer disturbances. |
| [From User Preferences to Optimization Constraints](https://arxiv.org/abs/2503.21360) | Italian user requests paired with formal appliance constraints; authors report public data/code | Closest preference-to-constraint resource. English adaptation needs new annotation; the stated task does not supply the complete recovery protocol. |
| [PersonalHomeBench v3](https://arxiv.org/abs/2604.16813v3) | Personalized contextual tasks, household tools, reactive/proactive reasoning and partial observability | Important novelty overlap for personalized planning. The inspected abstract does not establish physical HEMS recovery labels; full artifact/schema audit remains a task. |
| [SmartBench](https://arxiv.org/abs/2603.06636) | Normal/anomalous device states and transition contexts, anomaly detection | Important anomaly benchmark; inspect full schema before reuse. Anomaly recognition alone is not measured post-intervention energy-system recovery. |
| [Trail and Trek datasets](https://arxiv.org/abs/2611.00610) | Typed smart-home decisions, request variation, home-description robustness and conversational memory | Direct overlap with decision-model control; do not claim decision models in smart homes are new. HEMS recovery and overhead require our own experiments. |
| [CityLearn dataset documentation](https://www.citylearn.net/overview/dataset.html) | Schema-linked building, weather and other scenario inputs | Simulation foundation, with request/contract, disturbance and recovery-scoring layers added here. Current online documentation is not proof of features in the locally pinned 3.2.0. |
| [BOPTEST project](https://ibpsa.github.io/project1-boptest/) | Building emulators, REST interaction, standard control KPIs | Related executable-control benchmark; not selected to replace CityLearn. The described scope does not supply our full language-to-recovery records. |
| [LBNL FDD data](https://faultdetection.lbl.gov/); [DOE dataset record](https://catalog.data.gov/dataset/lbnl-fault-detection-and-diagnostics-datasets) | Labeled faulted/fault-free HVAC operating time series from simulation, laboratory and field sources | Useful fault-taxonomy and diagnostic validation reference; commercial HVAC scope does not directly supply residential EV/PV/storage recovery episodes. |
| [LLMs for Agentic HEMS](https://arxiv.org/abs/2607.04569); [EcoHome author repository](https://github.com/sokistar24/ecohome-energy-agent) | Natural-language energy scheduling; repository describes forecast/price tools and sample household data | Close scheduling and software-stack overlap. Audit evaluation assets before claiming reusable benchmark coverage or exact baseline reproduction. |

Availability above means inspected primary descriptions/repository listings, not
downloaded and validated datasets. License, exact version, schema completeness,
language, simulator compatibility and reusable artifact checks are P2.10/P9.1
gates. No performance results from these resources are imported into this study.

## Unit of evaluation

Use an **executable episode bundle**, not a table with one supposedly unique
correct plan. Separate three records:

| Record | Essential fields | Access |
| --- | --- | --- |
| Episode input | Opaque episode ID, English user request, confirmed preference contract, permitted initial observations/history, issue-time-valid forecasts, device capability schema, public event messages, clock/horizon, allowed operations | Runtime controller |
| Evaluation specification | True root causes and mechanisms, onset/severity, hidden plant configuration, future realized inputs, request feasibility evidence, recovery eligibility, success/deadline predicates, optional acceptable candidate sets | Evaluator only |
| Run result | Method/config IDs, selected intervention(s), numerical plans, tool calls, observations, verification outcomes, failures, runtime and costs | Written after execution; evaluator results excluded from runtime retrieval |

`selected_intervention` and `plan` are outputs of a particular method/run. Optional
reference demonstrations must be labeled as examples and kept out of test-time
inputs. One scenario can admit multiple valid interventions and schedules.
Replace `Programmable` with **`request_feasibility`** containing status
`feasible`, `infeasible`, or `undetermined`, assessment time, horizon, assumptions,
assessor/model version and evidence. Separate this from post-disturbance
`recovery_eligibility`; an initially feasible request can become infeasible.

Ambiguous requests also need a `request_status` such as `needs_clarification`;
missing a departure time does not by itself mean physical infeasibility.
Feasibility certificates under an approximate solver model are model-conditional.
Validate witness plans in the plant; failing to find a plan is not an infeasibility
proof. Keep unknown cases out of the fixed recoverable primary cohort while
reporting their frequency and results separately.

## Scenario coverage

Start with the agreed five families and validated available channels:

1. Confirmed preference updates and stale/mismatched encoded contracts. Legitimate
   user changes are events, not physical equipment faults.
2. PV, outdoor-temperature and fixed-load forecast errors, preserving issue times.
3. Operational Twin thermal-response and battery-efficiency mismatch.
4. HVAC capacity, EV charging-power, PV-output, battery power/capacity/efficiency
   degradation. Software can compensate or reschedule, not physically repair a device.
5. Delayed/missing plan delivery and stale schedule/model/preference versions.

Progress from healthy controls and isolated abrupt persistent cases to selected
simultaneous/cascading cases, then gradual/temporary changes and observation
noise/missingness/delay. Sensor/actuator-specific new mechanisms require a separate
support audit rather than pretending CityLearn provides them automatically.
Use one home with HVAC, EV, PV, storage and fixed loads. Include heating/cooling
windows if supported, price/occupancy contexts, recoverable and infeasible cases,
and similar symptoms caused by different mechanisms. Freeze combinations and
severity ranges after physically grounded pilots.

## Construction pipeline

1. **Validate the simulation foundation.** Complete P1.4 annual sizing reproduction
   and the relevant channel, warm-up, unit and seasonal checks. Preserve original
   CityLearn 3.2.0 source and scenario provenance; implement fault wrappers with
   explicit versioning, not silent vendor patches.
2. **Define structured tasks first.** Sample constraints, deadlines, priorities,
   initial states and exogenous windows from documented supported ranges. Stratify
   coverage rather than draw every field independently or generate every Cartesian
   combination. Establish healthy/reference runs.
3. **Inject controlled mechanisms.** Save onset, severity, duration and affected
   equation/channel privately. Check that the intended mechanism occurs and that
   plant state changes do not silently alter Twin parameters.
4. **Establish evaluation eligibility.** Produce independent witness/reachability
   evidence and label feasible, infeasible or undetermined before evaluating
   controllers. Construct common reactive handover snapshots separately from
   prevention episodes; retain rejected-generation reasons and coverage counts.
5. **Render English requests.** Use controlled templates plus optional LLM
   paraphrases from the structured contract. Human-review slot fidelity, units,
   time references, hard/soft distinctions and ambiguity. Language generation
   cannot determine fault truth, feasibility or physical success. Annotate a
   reviewed subset independently with adjudication and disagreement reporting.
6. **Split by physical and semantic groups.** Assign base episode/weather window,
   scenario seed and all paraphrases to one split. Separate fitting, calibration,
   development and final test. Hold out selected mechanism combinations/severities
   and request-template families. Prevent history/forecast-window overlap; group
   all related variants for statistical inference.
7. **Run controlled baselines and audits.** Validate the evaluator using known
   success/failure cases, then rule control, optimizer-only and diagnosis-free LLM
   baselines. Audit prompt/tool/store access for hidden labels and future leakage.
8. **Freeze and package.** Choose dataset/repeat counts from coverage and independent
   power pilots; freeze manifests, generator versions, hashes, scoring and splits.
   Publishable package needs a data card, license/provenance, regeneration scripts,
   baseline logs, limitations and executable scorer. Publication remains separate.

Jev training data are decision snapshots collected only from development runs,
including states reached after mistakes. Store candidate sets, available evidence,
point ID and acceptable-choice/replay labels. Calibrate point-specific gates on
separate development data; never train on private final-test labels or traces.

## Dataset contribution criteria

The contribution is conditional on producing a validated executable resource that
other methods can run against, not merely synthetic rows or paraphrases. Required
evidence includes scenario coverage, label checks, feasibility provenance, split
integrity, hidden-truth isolation, multiple valid plans, independent scoring,
baseline performance, reproducibility and licensing. Limit generalization claims
to the tested home, simulator and synthetic scenario distribution.
