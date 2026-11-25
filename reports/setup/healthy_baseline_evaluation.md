# P3.6 matched healthy-operation evaluation

Completed on 2026-11-24 for the development simulator. The EV experiment
compared four controller paths on four matched window/seed combinations.
The thermal experiment ran separately because the approved LA-UPAHEM
adaptation covers HVAC and stationary storage.

## EV scheduling

The healthy winter pilot starts at row 0 and the development summer
window starts at row 4344. Each uses seeds 2022 and 2023 on the same
nominal custom plant. All methods started with the same EV energy and
received the same published tariff and confirmed departure target. HVAC
and battery commands stayed at zero. Each run executed 32 transitions,
including the 14 scored intervals from the declared arrival to the
departure boundary. No model had access to future realized demand, PV
generation or the reserved test window.

| Method | EV targets met | Mean departure SOC | Mean household import cost | Mean EV grid energy |
| --- | ---: | ---: | ---: | ---: |
| Rule-based | 4/4 | 93.16% | 10.69 | 27.68 kWh |
| MILP | 4/4 | 81.09% | 6.64 | 22.48 kWh |
| Direct scheduling with scripted replies | 4/4 | 80.04% | 9.67 | 22.00 kWh |
| El Makroum adaptation with scripted replies | 4/4 | 82.34% | 6.55 | 23.03 kWh |

The target was 80%. Import costs are in the fixture's tariff units over
the scored intervals, with zero export credit. The rule-based method used
maximum power until the measured target was reached, so departure SOC
overshot. The scripted direct provider also charged early but allowed a
fractional final action. The scripted El Makroum path selected a contiguous
tariff window and rechecked it before dispatch. The EV energy delivered
differs across policies, so this is a comparison of the executed policies
under a common minimum target. The MILP had lower import cost than the
El Makroum path in both winter runs and higher import cost in both summer
runs. The four groups support descriptive results.

## Thermal and storage

The rule-based controller and the adapted SAC actor faced the same healthy
summer episode and full-window 22.5–23.5 °C band for each seed. The actor
used the one-fit-episode candidate budget. Its fit and selection used
the disjoint fit and calibration windows. It was frozen before replay on
summer development, and its actuator commands included the P3.4 guard.
The rule-based battery stayed idle by policy. EV charging was inactive.
Comfort was scored at the start of each interval, including warm-up.

| Seed | Controller | Comfort violations | Violation burden | Import cost |
| --- | --- | ---: | ---: | ---: |
| 2022 | Rule-based | 68/72 | 86.10 °C-hours | 10.60 |
| 2022 | LA-UPAHEM with scripted replies | 66/72 | 113.31 °C-hours | 7.84 |
| 2023 | Rule-based | 68/72 | 86.10 °C-hours | 10.60 |
| 2023 | LA-UPAHEM with scripted replies | 63/72 | 88.18 °C-hours | 8.79 |

Neither thermal policy maintained the band. The SAC policy had fewer
violation intervals but greater accumulated deviation on both seeds.
The P3.2 thermal model's calibration findings limit the optimizer and
direct scheduling results to the matched EV comparison here. Live-model
ranking, robustness tests and statistical inference belong to the final
experiment protocol.

Reproduce from the repository root with
`./.venv/Scripts/python.exe scripts/simulation/evaluate_healthy_baselines.py`
and `./.venv/Scripts/python.exe scripts/simulation/evaluate_healthy_thermal.py`.
See the [EV evidence](healthy_baseline_evaluation.json) and
[thermal evidence](healthy_thermal_evaluation.json) for per-run results.
