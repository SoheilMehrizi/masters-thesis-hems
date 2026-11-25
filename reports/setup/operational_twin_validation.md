# P4.2 versioned Operational Twin

Completed on 2026-11-24. The Operational Twin loads an independent copy
of the nominal Reference Twin model. The nominal Operational version is
the active root. Candidate records contain the base model identity,
parent version, parameter values, availability step, and evidence
references. Each version ID is a digest of its canonical record.
Candidate files persist locally under `outputs/twins/operational/` by
default. Registering identical content returns the same version, and
loading a changed file fails verification.

The candidate interface supports a thermal output offset in degrees C and
a stationary battery multiplier on the nominal one-way transfer
efficiency. Thermal snapshots name one version and use the Reference
Twin's evidence gate. Candidate evaluation requires its explicit version
and respects that version's availability step. A sparse thermal window
preserves the abstention outcome.

The battery calculation predicts the effect of a signed, one-hour
terminal energy transfer from an explicitly supplied pre-transfer energy.
It interpolates the frozen nominal efficiency curve and checks nominal
energy and power limits. The pre-transfer value must already reflect any
applicable standby loss. Arbitrary command-to-transfer limits, aging and
capacity trajectories require a later rollout model.

Eleven checks passed. A synthetic thermal candidate added 0.75 °C to an
isolated model prediction. A separate candidate scaled battery conversion
efficiency to 80% of nominal in both directions. The nominal calculation
matched all four settled CityLearn battery transfers within 1e-6 kWh.
The candidate predictions left the plant, frozen Reference Twin and
active version unchanged. Restarting the service recovered the same
candidate IDs, lineage and predictions. Evidence references identify
provenance records. Their runtime eligibility audit and state
synchronization are P4.3 work.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_operational_twin.py`.
The [receipt](operational_twin_validation.json) records the versions and
prediction witnesses. Candidate promotion, calibration authorization and
rollback belong to P4.6.
