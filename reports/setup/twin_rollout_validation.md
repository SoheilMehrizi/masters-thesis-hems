# P4.5 isolated hypothetical Twin rollouts

Completed on 2026-11-24 for a bounded battery and conditional thermal
rollout. Each plan starts at the synchronized decision boundary and names
its preference version, forecast version, and assumption source. It
contains consecutive hourly intervals within the episode. A result
retains the input snapshot, plan and issued forecast digests, plus the
Reference and Operational model IDs and outputs for each interval.

Both branches start from the same eligible history and nominal SOC-based
energy estimate. They independently propagate the signed hypothetical
battery terminal transfers, standby loss and conversion efficiency.
An invalid transfer is rejected and blocks subsequent battery predictions
in that branch. A stale or unavailable opening SOC produces an explicit
missing-state result. The model assumes a compatible terminal transfer
under the nominal capacity and power curves. Command delivery, aging, EV
dispatch and full-home grid projections are outside this validation.

For thermal evaluation, the branch takes outdoor forecasts issued by the
starting boundary and explicitly declared features for other missing
inputs. Observed exogenous inputs take precedence. The proposed heating
and cooling demand can replace the corresponding hypothetical interval
features. Predicted indoor temperature feeds the next lookback window.
Each LSTM call starts with zero recurrent tensors, as in P4.1. Rolling
history feedback therefore establishes an isolated prediction mechanism
with a separate accuracy question relative to native recurrent CityLearn.
The current runtime allowlist still lacks enough inputs for full thermal
rollouts. The positive thermal witness uses declared synthetic inputs.

Ten checks passed. Alternative plans shared the same starting snapshot
and replayed exactly regardless of branch evaluation order. Plant state,
starting evidence, and active model identity stayed fixed during the
what-if calls. The nominal battery prediction matched three separate
CityLearn settled-energy measurements within 2e-6 kWh. A versioned
efficiency candidate changed the battery trajectory. A hypothetical
heating change altered the synthetic thermal trajectory. Tests also
rejected future-issued plans and forecasts, an out-of-episode horizon,
and a proposed indoor observation override.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_twin_rollouts.py`.
The [receipt](twin_rollout_validation.json) contains both branch traces
and the separate nominal-plant witness. The outputs are model predictions.
They provide no evidence that a real intervention has been executed or
that it will satisfy comfort requirements.
