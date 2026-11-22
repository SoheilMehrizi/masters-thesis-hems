# P2.1 healthy reference scenarios

Validated 2026-11-22. Healthy means the recovered custom Alameda plant runs
with its nominal equipment and without injected events or outages. Synthetic
EV schedules and tariffs remain part of the nominal scenario. The fixtures
start from normal CityLearn resets with seed 2022 and inherit the standard HVAC
warm-up. Each run has 72 controlled hourly intervals and one terminal row.

| Fixture | Controlled global rows | HVAC command | Maximum AC balance error |
| --- | --- | --- | --- |
| healthy-winter | 0–71 | +0.2 | 6.26 × 10⁻⁷ kWh |
| healthy-summer | 4344–4415 | −0.2 | 5.36 × 10⁻⁷ kWh |

Each case executed twice in independent environments. All four runs passed,
covering 288 transitions. Same-seed replay matched initial observations, actions,
observations, rewards and logged interval flows exactly. Checks covered nominal
initial ratings, action bounds, finite output, termination and energy balance.
Both cases exercised PV generation, connected EV charging and stationary battery
charge and discharge. The checker reads settled interval energy directly.

The fixture policy charges the EV at its maximum request while connected. The
stationary battery requests +0.5, −0.5 and 0 on successive 24-interval blocks.
These commands exercise the devices and carry no comfort or departure success
label. Request feasibility, recovery eligibility, held-out splits and final
benchmark sampling remain later gates. These are development fixtures for one
simulated home. Forecast issue times and civil time remain unverified.

[Versioned fixture](../../configs/simulation/healthy_reference_v1.json) ·
[Run evidence](healthy_reference_validation.json)

Reproduce with `.venv/Scripts/python.exe scripts/simulation/validate_healthy_reference.py`.
