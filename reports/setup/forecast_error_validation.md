# P2.3 forecast-error scenarios

Validated 2026-11-22 on the summer healthy development fixture. Four runs of
72 hourly transitions used seed 2022. The fixed actions, plant measurements,
observations and rewards matched exactly across the control and all variants.
The validator perturbs a separate forecast stream. It reads no supplied weather
or tariff forecast columns when generating that stream.

Forecasts begin after the first completed interval and predict steps +1 through
+6. Each prediction uses the value from 24 rows before its target when that
measurement is available. Otherwise it uses the last completed interval.
Every issued record contains the issue, target and source row indices. At each
issue the simulator supplies only the previous completed interval's weather,
PV and fixed load to the forecaster. These measurements are assumed available
in this development fixture. Using them in the benchmark requires the
corresponding observation-access contract.

The first affected issue offset is 34 and the exclusive end is 42. Values below
are absolute mean errors over the 48 affected issue/lead pairs per stream,
including zero-output hours. Realized targets are joined after the run.

| Case | Perturbation | Predictions changed | Control MAE | Perturbed MAE |
| --- | --- | ---: | ---: | ---: |
| PV | ×1.30 | 38 | 0.26145 kWh | 1.08681 kWh |
| Outdoor temperature | +2 °C | 48 | 0.56146 °C | 2.33437 °C |
| Fixed load | ×0.80 | 48 | 0.17644 kWh | 0.18075 kWh |

PV predictions already at zero remain zero. Each variant changes only the
selected channel and only during its issue window. Every input source row
precedes its issue, and every target follows it. Replacing the later
measurement suffix with different values leaves all forecasts issued before
that suffix exactly equal. The runtime forecast record carries forecasts and
indices. Complete simulator traces and matched-realization scoring are
validation evidence for the evaluator.

These provisional biases test the scenario mechanism. Severity selection,
forecast quality across windows and controller responses remain later work.
The causal fixture forecast is ready for integration. Supplied simulator
forecast columns have unverified issue times and must be excluded from the
future controller view pending the separate runtime access audit.

[Fixture](../../configs/simulation/forecast_error_v1.json) ·
[Validation evidence](forecast_error_validation.json)

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_forecast_error.py`.
