# P2.2 confirmed preference updates

Executed 2026-11-22. Both development cases passed on the P2.1 winter fixture.
The baseline and two matched runs each executed 72 hourly transitions with
seed 2022. The plant trace, observations and actions matched exactly across
all three runs. Only the evaluator's active preference contract changes.

| Case | Confirmed change | Measured result under the fixed schedule |
| --- | --- | --- |
| Occupied temperature update | At global step 24, target 23 → 25 °C and band 22.5–23.5 → 24.5–25.5 °C | At the confirmation boundary, indoor temperature was 18.48 °C in both runs. The occupied-band shortfall rose from 4.02 to 6.02 °C. |
| Earlier EV deadline | At global step 16, deadline 31 → 19. Target stays at 80%. | 61.89% at the earlier deadline versus approximately 100% at the original deadline. The reference schedule misses the updated requirement. |

Version 1 remains active before confirmation. Version 2 takes effect at the
start of the confirmed interval. The replay checks pre-confirmation score
identity, immediate scoring with the new band, and isolation of each change
from the other requirement. A confirmation against a stale contract version
is rejected. This checks the preference update boundary. Stale plan delivery
belongs to P2.6.

Temperature is evaluated at the start of the interval using the initial or
last returned temperature and the current occupancy indicator. The EV deadline
uses stored SOC after the last interval before the deadline. The earlier EV
requirement is an evaluator deadline overlay. The underlying plug schedule and
physical departure remain at the original rows so the fixed-action comparison
isolates the preference change. This fixture establishes a miss by one policy.
Feasibility, controller response, physical departure changes, benchmark splits
and final severity selection remain separate validation work.

[Fixture](../../configs/simulation/preference_drift_v1.json) ·
[Run evidence](preference_drift_validation.json)

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_preference_drift.py`.
