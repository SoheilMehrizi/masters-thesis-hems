# P4.1 frozen Reference Twin

Completed on 2026-11-24. The Reference Twin loads its own inference-only
network and nominal equipment parameters from the audited Custom Alameda
configuration. The version manifest pins the schema and LSTM weight
digests and identifies the CityLearn source revision. The validation
runner checks that revision and verifies the tracked source is clean.

The model identity includes the manifest digest. Reads return independent
copies of the nominal HVAC, stationary battery, PV, charger and EV battery
parameters. The runtime object takes no plant handle, reads no scenario
trajectory, and shares no recurrent state or parameters with the plant.

An input snapshot contains typed samples with channel, source step,
availability step and provenance. It selects the latest revision available
at the decision boundary. Future or late samples have no effect, and
conflicting same-time revisions are rejected. The indoor-temperature
feature is lagged by one interval relative to the other model features.
Each standalone prediction rebuilds the input window and initializes its
recurrent state to zero. A corrected eligible indoor sample changed the
prediction while preserving the model identity.

Eleven checks passed. Three isolated CityLearn witnesses verified
first-window parity in winter, summer and winter before an injected
heating derating. Parity used complete evaluator-only feature windows
with a fresh recurrent state. The plant's later trajectory changed after
derating while the frozen Reference Twin parameters and first-window
prediction stayed fixed. This tests numerical wiring and model isolation.
Later recurrent-state parity and rollout accuracy require separate tests.

With only indoor and outdoor temperatures, the Twin reports
`missing_evidence` and emits no temperature. The active LSTM also expects
calendar encodings, thermal demand, solar irradiance and occupancy inputs.
The parity fixture uses privileged inputs solely for evaluation. Runtime
feature mapping and state synchronization are P4.3 work. The frozen LSTM
also requires a decision-time feature policy before it can provide
comparable HVAC forecasts. P4.1 leaves the MILP thermal approximation
provisional.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_reference_twin.py`
from the repository root. The [receipt](reference_twin_validation.json)
records model identity, nominal parameters, parity and missing-input checks.
