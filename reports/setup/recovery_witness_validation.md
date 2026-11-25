# P2.13 recovery witness and draft cohort evidence

Validated 2026-11-23. Two distinct schedules were executed on the winter
reference with the same state, seed and commands through the handover at step 14.
The occupied room starts below the original 22.5–23.5°C band. A bounded heating
rule then restores the band at steps 17–19 in both replays. One schedule charges
the EV from arrival. The other waits three intervals before charging. Both meet
the original 80% target at the start of step 31. Action bounds and nominal
energy-balance checks pass over both 72-transition runs.

This is a conditional witness for a three-interval verification window with
latest restoration start 22. These are pilot settings. The temperature
violation recurs at step 20, so the witness cannot certify full-horizon
prevention. No controller comparison outcomes entered the witness selection.

| Candidate | Evidence | Draft placement |
| --- | --- | --- |
| Nominal winter, occupied comfort violation at handover | Two replayed schedules meet the three-interval restoration check and the EV deadline | Reactive development candidate |
| Sustained winter compliance through EV deadline | Both schedules leave the comfort band at step 20 | Undetermined. Keep outside prevention cohort pending an independent witness. |
| Earlier EV deadline at step 19 | Even lossless charging reaches at most 66% under the separately audited home-charger assumptions | Conditional infeasibility fixture |
| Recovery after injected disturbances | Remaining cases lack joint requirement witnesses | Undetermined |

The reactive and prevention cohorts remain unfrozen. To freeze them, validate
prevention and disturbed-case witnesses under the agreed windows and tolerances,
retain exclusions, and record cohort membership before comparing methods.

[Simulator traces](recovery_witness_validation.json) ·
[EV capacity bound](ev_feasibility_validation.json)

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_recovery_witness.py`.
