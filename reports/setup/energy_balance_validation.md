# P1.8 — device and energy-balance validation

Executed 2026-11-22. Six cases passed, covering 432 hourly transitions across
custom and frozen scenarios at starts 0, 4344 and 8687. Each window has 72
transitions. The stationary battery receives +1 for 24 intervals, −1 for 24,
and zero for 24. EV charging requests +1 when that action exists; HVAC is zero.
Pinned clean source and recovered payload hashes are checked. No original
scenario, equipment, source or dependency was changed.

## Results

- Battery reached SOC above 0.99 and below 0.01 in every case. Charge/discharge
  signs, nominal power limits, SOC bounds and zero-command terminal flow passed.
- Stored battery energy agrees with pre-action energy plus the signed terminal
  transfer using the battery's effective efficiency. Maximum residual:
  2.903708349322187e-7 kWh.
- EV AC consumption remains in [0, 7.2] kWh per hourly interval and is zero when
  disconnected. AC energy times charger efficiency agrees with EV battery
  terminal energy; connected EV SOC stays within [0, 1]. P1.5 separately covers
  arrival/departure semantics and target feasibility.
- PV bus generation matches negative nominal power times the supplied W/kW
  profile divided by 1000 for each hourly interval, within float32 tolerance.
- Household grid exchange equals cooling, heating, DHW, fixed load, stationary
  battery and EV consumption plus signed PV generation. Maximum absolute
  residual: 6.556510925292969e-7 kWh.
- Every episode terminates after exactly 72 transitions without truncation.

Absolute energy residual tolerance is 1e-5 kWh, allowing accumulation of float32
rounding. PV and charger conversion checks use rtol=2e-6 and atol=2e-6.
These are numerical accounting tolerances, not physical calibration errors.

[Detailed results](energy_balance_validation.json) retain configurations and all
432 interval component balances, commands and stationary-battery SOC values.

## Scope and limits

This validates nominal hourly grid-connected behavior in the selected windows.
It does not establish real-house accuracy, outage/curtailment behavior, V2G,
subhourly behavior, fault mechanisms or full-year aging. The battery energy
check starts from its current pre-action energy: it checks transfer conversion,
not an independent reconstruction of standby losses or capacity-aging laws.
No demand-response, deferrable-load or escalator components exist in these
reference cases. Broader benchmark variants require their own validation.

Run `.venv/Scripts/python.exe scripts/simulation/validate_energy_balance.py`.
The script fails on any violated assertion and writes fresh evidence only after
all cases pass. P1.9 determinism, logging and KPI interpretation is next.
