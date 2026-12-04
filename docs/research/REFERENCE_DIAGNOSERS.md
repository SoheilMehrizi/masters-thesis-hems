# Reference-paper diagnostic baselines (approved 2026-12-04)

Three diagnosers from the project's reference library replace the Dynamic SCM inside
the otherwise unchanged workflow (same planner, Twin ranking, agent step and gate).
Code: `src/hems_sim/diagnosis/reference_baselines.py`; fitting:
`scripts/simulation/fit_reference_diagnosers.py` (fit windows; free parameters chosen on
calibration windows by each paper's own criterion); methods `dbn_diagnosis`,
`eecl_diagnosis`, `agentic_fdd_diagnosis`. Each is diagnosed hourly from the same public
evidence as the SCM: measured meters and temperature against the Twin's nominal
prediction for the dispatched command ("expected value").

## 1. Diagnostic Bayesian network — Mosteiro-Romero, Wang, Taal et al. (2026)

*Whole building HVAC diagnostic Bayesian networks for comfort-related fault detection
and diagnosis*, Building and Environment 305, 115265.

| Paper mechanism | Kept / changed | Implementation |
| --- | --- | --- |
| Binary fault nodes (component, control, sensor) and binary symptom nodes | Kept | 5 equipment faults (component), Twin thermal mismatch (control), indoor temperature sensor (sensor) |
| Symptom = \|measured − expected\| > ε (Eq. 2) | Kept | Expected = Twin nominal prediction for the dispatched command; 6 channels |
| Data-driven thresholds ε = k·σ of fault-free deviations, k ∈ {0.5, 1, 3} (Eq. 3) | Kept | σ from fit-split fault-free hours; k selected on calibration windows |
| Priors 2 % component, 5 % control, 2 % sensor (operational case, Table 3) | Kept | Fixed |
| Noisy-OR CPTs, leak 0; "Uniform" 95 % or "Weighted" strong 90 % / weak 30 % | Kept | Case selected on calibration windows with k; the "P&ID" case needs a piping diagram and is omitted |
| Structure from expert knowledge (sensors downstream of each fault) | Adapted | Expert links for the home: heating → temperature, heating energy; cooling → temperature, cooling energy; EV charger → EV energy; battery discharge → terminal energy (strong), stored energy (weak); battery efficiency → stored energy (strong), terminal energy (weak); thermal mismatch → temperature (weak); temperature sensor → temperature (strong) |
| Exact inference (pgmpy variable elimination); fault present if posterior ≥ 50 % | Kept | Exact enumeration over the 2^7 fault states (same posterior as variable elimination, no new dependency) |
| Hourly isolation | Kept | One update per hour, no temporal memory |
| Selection by isolation performance | Kept | Average isolation accuracy (Eqs. 7–9 of Huang et al., same definition) |

For Twin ranking, each catalogue hypothesis receives the joint posterior of exactly its fault
set. A present-fault set that is not in the catalogue (for example the sensor fault) gives
status `unknown`.

## 2. Eigen-Entropy causality learning (EECL) — Huang, Ghalamsiah, Patharkar et al. (2024)

*An entropy-based causality framework for cross-level faults diagnosis and isolation in
building HVAC systems*, Energy and Buildings 317, 114378.

| Paper mechanism | Kept / changed | Implementation |
| --- | --- | --- |
| Evidence nodes = sensor time series | Adapted | The 6 residual channels (the only evidence with an expected value usable online); the paper had 50 sensors |
| Algorithm 1, lines 1–7: random-forest importance > 0.05 for all faults, pairwise faults and fault vs baseline; rank by maximum score | Kept | scikit-learn RandomForestClassifier (200 trees, seed 0) |
| Lines 8–17: per day, normalise to baseline; EE of the cosine-similarity magnitude matrix on the first q samples (Eqs. 4–6); NEE = EE/q < ε → synchronous; PN (Eq. 2) ≥ 0.5 or drop the last-ranked node | Kept | A "day" = the 16 post-onset hours of one fit episode; its baseline = the healthy episode of the same window and seed |
| ε from a sensitivity test over 0.001–0.005, selected by SIA = AIA / evidence nodes (Table 5) | Kept | Selected on calibration windows |
| BN = faults linked to their selected evidence; predefined priors and CPTs | Kept | Priors and the "Uniform" CPT of the DBN above; symptom thresholds = the DBN's selected k·σ |
| Faults learned | Restricted | Only faults with fit-split fault data (the 5 single equipment faults) |

If no evidence set reaches PN ≥ 0.5, the top-ranked node is kept and the PN trace is recorded.

## 3. Agentic FDD — Li et al.

*Agentic fault detection and diagnosis for building HVAC systems using AI agent,
ontology, and diagnosis rules.*

| Paper mechanism | Kept / changed | Implementation |
| --- | --- | --- |
| Ontology of equipment, points and control loops (Brick) | Adapted | `configs/simulation/home_ontology_v1.json`: heat pump, zone, EV charger, battery, PV; three control loops |
| Generalised rules per loop, in order A sensor, B actuator, C load, D plant in other loops, E setpoint | Kept | Temperature loop: objective = comfort band; A: \|measured − virtual model\| > threshold; B: commanded HVAC energy shortfall; C: no sensor/actuator fault at full command; E: otherwise. D: EV charger and battery loops (energy shortfall; stored-energy deviation) |
| Virtual model driven by measured power, assumed fault-free | Kept | Twin thermal model driven by the measured heating/cooling energy |
| Thresholds from system configuration | Adapted | 3·σ of fit-split fault-free deviations (not tuned) |
| AI agent runs the tool and reports | Kept | Scripted runs pass the tool's findings through; a live model (`make_afdd_agent`) receives ontology, tool explanation and findings and returns the fault set; an invalid or unavailable reply keeps the tool's result |

Sensor and setpoint findings are outside the catalogue (status `unknown`); a load finding maps
to the Twin thermal-mismatch hypothesis.

## Shared limits

All three are static hour-by-hour diagnosers, as in their papers; only the SCM accumulates
evidence over time. None was designed for EV or battery equipment; their extension to those
loops follows each paper's own rule for adding faults and symptoms.
