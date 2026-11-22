# P1.9 — replay, run logs and KPI interpretation

Six cases passed across the recovered custom and frozen scenarios. Each case
uses 48 hourly transitions, with starts 0, 4344 and 8687 and respective HVAC
commands +0.2, −0.2 and 0. Each case ran twice with exports and once without,
for 18 runs and 864 transitions. All runs used explicit seed 2022 and the
project CPU flat-interface configuration.

- Saved configurations agree with result metadata. Results occupy distinct
  run directories and appear in the completed-run listing. Every trace has
  the expected controlled global rows and final termination flag.
- Same-seed JSON trajectories match exactly within each case. Community and
  KPI CSVs match byte for byte. Running without exports preserves the trajectory.
- Building and district native control KPIs match interval sums for imports,
  exports, signed net exchange and cost. Import is the positive part of grid
  exchange and export is the magnitude of the negative part. Net is import
  minus export. Custom cost also matches hourly import times the scenario tariff,
  with zero export credit. Native currency labels are generic here. The custom
  tariff uses arbitrary currency units. Example winter totals are 101.806445 kWh
  imported, 15.914472 kWh exported, and 22.876956 units of import cost.
- The terminal flat observation exposes the previous interval's net energy
  because the clock does not advance after the last action. The native export
  includes the final controlled interval. Aggregate from interval rows and
  avoid summing the net-energy observation column. In the custom winter case
  the two terminal values are 1.881288 and 1.780851 kWh respectively.

Use controlled row indices as the time reference. Native calendar labels have
unverified civil time. Control totals cover all 48 executed intervals including
HVAC warm-up. Native baseline, business-as-usual, comfort and other KPI families
fall outside this formula audit. The validated totals are simulator accounting
checks. The thesis recovery metric and benchmark controllers have separate
acceptance criteria in later phases. Replay evidence covers these sampled
single-process CPU runs with an explicit seed.

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_run_kpis.py`.
[Machine-readable results](run_kpi_validation.json) records case totals and paths
to the detailed exports under ignored `outputs/p19/`.
