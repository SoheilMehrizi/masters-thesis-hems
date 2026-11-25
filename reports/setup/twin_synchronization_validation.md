# P4.3 Twin state and history synchronization

Completed on 2026-11-24 for the current hourly controller view. Each episode
keeps a bounded arrival history. The synchronization service converts the
same eligible inputs into a frozen Reference snapshot and a version-pinned
Operational snapshot. The 14-step arrival budget used here is a development
setting. The service accepts the allowlisted controller payload, and both
Twin runtime objects remain separate from the plant.

- Observations preserve the source boundary, availability boundary, unit,
  and data source. At and after local boundary 14, an indoor observation
  maps to the completed interval rather than to a future prediction target.
  The first predicted temperature becomes available at boundary 14 and
  supersedes the pre-control temperature for interval 13.
- The stationary battery estimate uses measured SOC and frozen nominal
  capacity. It carries the completed-interval marker when available. EV
  energy is estimated only with a matching connected observation and
  admissible SOC. The EV source boundary is retained because the channel
  combines arrival SOC and settled SOC semantics.
- Observed dataset hour supplies sine and cosine features. Issued forecasts
  keep their issue and target steps in a separate record. Future targets are
  not treated as measurements or used to fill gaps in the LSTM window.

Thirteen checks passed. Streaming and batched synchronization matched
exactly. Truncating the future suffix left the synchronized frame unchanged.
Delayed and masked measurements stayed delayed and masked. Malformed,
evaluator-only, future, and conflicting records failed without changing the
accepted state. The winter and nonzero-start summer boundary tests agreed.
The runtime regression fixtures use saved simulator traces as sources for
the existing controller projection. The synchronization code receives
only the resulting view.

Both Twin predictors still report missing thermal evidence on the current
allowlist. The LSTM needs thermal demand, irradiance, occupancy, and
additional calendar features. Those features need audited observations or
explicitly labeled estimates before a full runtime prediction is possible.
Synchronization neither alters nominal parameters nor calibrates the HVAC
model.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_twin_synchronization.py`.
The [receipt](twin_synchronization_validation.json) records the boundary
witness, both model snapshots, and their abstention outputs.
