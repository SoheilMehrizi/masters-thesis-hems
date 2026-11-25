# P3.1 rule-based HEMS validation

Completed on 2026-11-23 for the single-home development simulator. The
controller calculates one interval of commands using the current allowlisted
observations, the confirmed preference version and the authorized actions.
HVAC uses proportional room-temperature feedback and a correction based on the
measured outdoor temperature. The rule prevents cooling at or below the lower
comfort boundary and heating at or above the upper boundary. The runner
suppresses HVAC commands during the first 14 intervals. The gains were selected
during development after the initial proportional rule oscillated in replay.

The EV charges at the maximum available setting while connected and below
target before the confirmed deadline. Missing connection or SOC data suppress
charging. The stationary battery stays idle, PV operates as modeled and fixed
loads are exogenous. The controller uses no forecasts, tariff optimization, or
occupancy labels. The evaluator determines when the comfort band applies for
scoring. Plant fault injection and the evaluator's scoring records remain
outside the decision inputs.

Six 72-interval fixtures ran with seed 2022. An additional winter replay
reproduced the complete plan and evaluator trace exactly. The runner checked
authorized action names, command bounds, charger connection, and realized
EV energy and SOC limits before or after each action as appropriate.
The policy checks also exercised missing measurements, unauthorized commands,
HVAC saturation and rejection of a private observation field.

| Development fixture | EV deadline | Occupied comfort violation intervals | Cohort endpoint |
| --- | --- | ---: | --- |
| Healthy winter | Met | 68 | |
| Healthy summer | Met | 68 | |
| Confirmed warmer target | Met | 68 | |
| Confirmed earlier deadline | Missed | 68 | |
| Winter heating derating | Met | 70 | Reactive recovery failed |
| Summer EV derating | Met | 68 | Prevention failed |

The earlier deadline yielded 61.89% SOC against the confirmed 80% target.
Frequent comfort violations and both failed cohort endpoints are outcomes of
the baseline. Implementation verification covers the policy and scoring
behavior. Final calibration, matched controller comparisons and held-out
evaluation remain separate.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_rule_based.py`
from the repository root. It saves command logs and evaluator traces under
`outputs/benchmark/p3-rule-based-v1/`. The
[validation receipt](rule_based_validation.json) records their hashes, fixture
hashes, departure SOC, net energy and occupied violation degree-hours.
