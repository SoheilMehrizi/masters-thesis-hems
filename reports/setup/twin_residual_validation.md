# P4.4 prediction evidence and residuals

Completed on 2026-11-24 for the current controller-facing evidence view.
Each prediction record identifies its episode, producer, producer version,
input digest, issue and capture boundaries, target interval, quantity,
unit and outcome. Twin abstentions retain their missing-input list. A
residual record identifies that exact prediction and, when available, the
matched observation and its source and arrival boundaries. Both record IDs
are deterministic content digests.

Residuals are signed as observed minus predicted. Outdoor temperature is
matched at its target boundary. Indoor temperature is matched to the
post-control observation at the following boundary once the LSTM is
active. A delayed observation can settle a residual when its original
source matches that target. An observation from a different episode,
quantity, unit or interval cannot substitute. Pending, missing,
unsupported and abstained outcomes have no numeric residual.

Nine checks passed. On the same simulator trace, at step 4383 the nominal
outdoor forecast had a 0 °C residual and the warm-biased forecast had a
−2 °C residual. The delayed view yielded no residual at the target boundary
and reproduced the nominal residual when the observation arrived two
intervals later. Replacing future data with a truncated prefix left the
captured records unchanged. Both real Twin predictors abstained from
indoor forecasts on the current allowlist. A separately labeled synthetic
prediction verified the positive indoor timing path.

PV and fixed-load forecasts are retained as prediction evidence. Their
direct measurement channels are outside the current controller allowlist.
Battery conversion still requires a comparable measured pre-transfer state
and terminal transfer before it can be scored as a runtime residual.
Residuals are evidence for later discrepancy assessment. This phase
assigns no cause or diagnostic threshold.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_twin_residuals.py`.
The [receipt](twin_residual_validation.json) records the predictions and
residuals. All 13 synchronization regression checks also passed.
