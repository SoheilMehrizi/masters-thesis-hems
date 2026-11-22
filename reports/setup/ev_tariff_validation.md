# P1.5 — synthetic EV schedule and tariff validation

Executed 2026-11-21. Scope: the recovered `custom_alameda` scenario, using the
pinned CityLearn 3.2.0 source and episode seed 2022. No recovered files,
equipment parameters or vendor code were changed. No dependency was added.

## Method and results

The executable validator independently reconstructs the expected input columns
from the generator rules in `data/recovered/extensions.py`; it does not execute
that script or its unrelated historical experiments. It checks all annual rows,
then executes maximum-rate, off-peak-only and zero-charge policies over three
72-transition windows. All other device actions are zero. These are charging
feasibility witnesses and negative controls, not optimized HEMS controllers.

**11/11 checks passed:** source provenance, annual input audit and nine runtime
policy/window combinations. [Machine-readable evidence](ev_tariff_validation.json)
includes all 648 controlled intervals, commands, charger consumption, SOC,
departure results, input hashes, source commit and validator hash.

| Check | Observed result |
| --- | --- |
| Building, EV and tariff row alignment | All have 8,760 rows; hour labels repeat 1–24 |
| EV connected state | 5,110 rows; labels 18–24 and 1–7 |
| Incoming state | 365 rows; label 17 |
| Departure boundaries | 365 transitions to disconnected state at label 8 |
| Full arrival-to-departure sessions | 364, each with 14 charging intervals |
| Annual edges | Initial 7 connected intervals; final 7 connected rows form partial sessions |
| Target | CSV 80% loads as SOC fraction 0.8 |
| Arrival SOC | CSV 30% loads as fraction 0.3 and is applied at scheduled arrival |
| Episode initialization while already home | Schema initial SOC 0.25; no reconstructed prior charging history |
| Peak price | 0.35 arbitrary currency/kWh; 1,825 rows, labels 16–20 |
| Off-peak price | 0.18 arbitrary currency/kWh; 6,935 rows |
| Price forecasts | Exact +6/+12/+24-row lookup, clamped at row 8,759 |

## Departure feasibility

The EV battery is 40 kWh with nominal power 7.2 kW. The charger allows 7.2 kW
charging and zero discharging; configured charger and battery efficiencies are
both 0.95. Actual charging also passes through the battery's power/efficiency
curves and capacity-aging logic. Feasibility therefore uses executed simulator
witnesses rather than a simple energy/power division.

| Inclusive window bounds | Maximum-rate departures met | Off-peak-only departures met | Zero-charge departures met |
| --- | --- | --- | --- |
| 0–72 | 3/3 | 3/3 | 0/3 |
| 4344–4416 | 3/3 | 3/3 | 0/3 |
| 8687–8759 | 3/3 | 3/3 | 0/3 |

Across charging witnesses, departure SOC was approximately 99.9988–99.9996%,
above the 80% target. Zero-charge departures were 25% for the initial partial
session and 30% after scheduled arrivals. A normal complete session contains
11 off-peak charging intervals. The witness policies deliberately keep requesting
charge up to the simulator's limits; they are not target-stopping controllers.

At each departure the validator scores SOC **after the final connected action**,
before an away-state update. It verifies that connected/incoming object states
match CSV states, departure countdowns match row boundaries, and observed current
and forecast prices match the corresponding global row. Disconnected intervals
and zero commands consume zero charger energy; observed charger energy remains
between 0 and 7.2 kWh per hourly interval. Episode termination occurs after the
expected number of transitions. End-of-window sessions without departure are
not scored as completed departures.

## Interpretation and remaining boundaries

P1.5's synthetic-input and sampled departure-feasibility checks pass. This does
not establish full-year closed-loop EV feasibility: the annual schedule is
audited completely, but dynamic witnesses cover only the three stated windows.
Long-term aging and generalized battery/energy-balance behavior remain P1.8/P1.9.

The generator defines its clock as `building.hour % 24`. The verified statements
above use **dataset hour labels**, not verified civil-clock intervals. The
calendar timezone and whether labels denote interval starts or ends remain
unresolved; do not translate these boundaries into real-world 18:00/08:00 claims
without a separate calendar decision. P1.6 must retain that distinction.

The input forecasts are deterministic synthetic future-price lookups, not
measured forecasts. At the annual tail they repeat the last price instead of
continuing the daily tariff. The current schema exposes them to observations;
this audit does not approve their information availability for future benchmarks.
No inferred real tariff, realistic driving model, cost-optimality or whole-house
comfort/safety claim follows from these tests. Native KPI interpretation remains
P1.9; these departure checks use explicit external scoring.

No critical scenario change was needed or made. If later work changes clock
mapping, initial-session SOC or forecast-tail policy, use a separate versioned
scenario and obtain researcher approval before treating it as the reference.

## Reproduce

```powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_ev_tariff.py
```

The validator returns nonzero on any failed check and writes fresh JSON evidence.
Recovered package hashes are verified before and after execution. The historical
extension results are not used as new test evidence. Next task: P1.6, observation,
action, reset and LSTM warm-up validation across intended windows.
