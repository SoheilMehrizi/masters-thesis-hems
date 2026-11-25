# P2.13 development cohort validation

Validated 2026-11-23. The [development cohort manifest](../../configs/simulation/cohort_fixture_v1.json)
freezes one reactive case and one prevention case for replay under seed 2022.
The selections use evaluator witnesses and matched no-correction controls.
No candidate controller outcomes were used. Both pairs have identical
trajectories through the respective handover.

| Case | Qualification | Witness result |
| --- | --- | --- |
| Winter heating derating | At local step 14, occupied temperature is 18.21°C. Heating capacity is reduced by 20%. | Comfort returns to 22.5–23.5°C at steps 17–19 and the EV reaches 99.999% against an 80% deadline at step 31. The matched no-correction run fails the restoration check. |
| Summer EV charger derating | At local step 26, occupied temperature is already in band. Charger power is reduced by 20%. | Charging after handover reaches 94.95% at step 31. Temperatures remain between 22.83°C and 23.27°C through the deadline. The matched run that omits charging reaches 30%. |

The reactive witness scales its heating command using the known derating.
That parameter is available to the evaluator and is excluded from controller
inputs. Verification uses the provisional three-step window, with latest
restoration start 22. Later recurrence does not change the finite-window
result and remains visible in the trace. The prevention contract is scored
from local step 26 through step 31. Previous intervals prepare the common
state. The observed departure requirement remains 80% at the original
scheduled departure.

The [earlier-deadline bound](ev_feasibility_validation.json) retains the
conditionally infeasible EV case. Sustained winter prevention and untested
disturbances stay outside the verified cohorts as undetermined. The tested
development memberships, fault parameters, horizon and seed are frozen by
manifest hash. Final evaluation allocation and held-out cohorts remain part
of the split and packaging gates. The cohort pilot defines no final sample size.

Thermal screening also used starts 240, 2400 and 6576. The latter two had
been proposed for calibration and test. Their exposed intervals are retained
in the split draft and excluded from those roles. Replacement candidates
2568 and 6744 pass the access-window overlap check and remain draft.

[Replay evidence](cohort_witness_validation.json)

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_cohort_witnesses.py`.
