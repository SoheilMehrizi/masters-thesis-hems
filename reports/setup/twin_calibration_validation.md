# P4.6 calibration authorization and rollback

Completed on 2026-11-24 for the local Operational Twin lifecycle.
Thermal fitting consumes version-matched, settled indoor temperature
residuals available by the decision boundary. It adds the mean observed
error to the current thermal offset and writes an isolated candidate.
Candidate evaluation uses disjoint calibration episodes and interval
targets. A supplied validation policy sets the sample count, minimum
mean absolute error improvement, and maximum allowed absolute error.
The report digest binds the candidate, base version and activation
revision to the policy, evidence and outcome.

A passing report can be reviewed for promotion. A local operator permit
identifies the reviewer, action, source and destination model, activation
revision, validated report and validity interval. The registry checks
its HMAC signature using a key provisioned outside the runtime model.
The reviewer allowlist and key are local configuration. The SQLite
transaction records each active change and atomically updates the
Operational pointer. An old approval stays stale after rollback even
when the previous model is active again. Rollback uses a separately
scoped authorization to restore the active model's retained parent.
Historical predictions can still explicitly select their saved version.

Twelve lifecycle checks passed. Synthetic residuals produced a 1.0 °C
offset. A separate matching holdout reduced mean absolute error from
1.0 °C to 0.1 °C. An adverse holdout failed. Missing, expired, mismatched,
replayed and unauthorized approvals were rejected. Two concurrent
attempts with the same permit resulted in one promotion. Authorized
rollback restored the original active model and survived reopening.
The frozen Reference Twin stayed unchanged.

The witness uses a disposable registry, synthetic evidence, a temporary
key and a synthetic reviewer. It makes no change to the project's
active model. Runtime thermal abstention remains until eligible inputs
are available. The implemented fit adjusts the additive thermal offset.
Battery efficiency candidates can be evaluated through P4.2 and P4.5,
with fitting and promotion validation outside this thermal policy.
Production user authentication and durable experiment logs remain later
integration work.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_twin_calibration.py`.
The [receipt](twin_calibration_validation.json) provides the candidate,
passing and failing reports, and promotion and rollback events.
Operational Twin, synchronization and rollout regressions also passed.
