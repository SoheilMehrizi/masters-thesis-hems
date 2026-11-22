# P1.7 — seasonal thermal-response reproduction

Executed 2026-11-22. Both retained reference maxima reproduced exactly.

| Experiment | Global window (inclusive) | HVAC off versus command | Maximum absolute temperature difference |
| --- | --- | --- | --- |
| Winter heating | 0–72 | 0 versus +0.2 | 6.253870010375977 °C |
| Summer cooling | 4344–4416 | 0 versus −0.2 | 8.733892440795898 °C |

The procedure follows the two Alameda pairs in recovered targeted.py: frozen
annual equipment, 73 rows and 72 transitions, explicit reset seed 2022.
Each pair uses separate environments; the active run is repeated independently.
Six runs total 432 transitions. Heating raises mean temperature and cooling
lowers it relative to off. Both pairs are identical through local interval 13;
HVAC action control starts at 14. Returned temperatures match internal
predictions after warm-up, and active-run replay is exactly equal.

All ten checks passed (five per season). The clean pinned CityLearn commit and
recovered payload integrity were checked. No source, configuration, equipment,
model or dependency changes were made. A report serialization issue in the
first execution was fixed; the complete script then reran successfully.

[JSON evidence and trajectories](seasonal_response_validation.json) retains
configuration, reference/validator hashes, new trajectories and comparison checks.
The original targeted.json and targeted_summary.json are absent from the
recovered package. Original maxima come from verification.json, whose verify.py
source traces them to the paired internal-temperature series. Thus exact
historical trajectory reproduction is not claimed; exact peak reproduction,
response direction and new-run repeatability are established.

This is simulator reference reproduction, not physical calibration or proof of
comfort, optimal control or real-house performance. P1.8 is next.

Reproduce: `.venv/Scripts/python.exe scripts/simulation/validate_seasonal_response.py`.
