# P1.6 — observation, action, reset and warm-up validation

Executed 2026-11-21. **12/12 cases passed**, comprising 24 episodes and 840
controlled transitions. Each case replays twice in the same environment with
explicit seed 2022. [Detailed JSON evidence](episode_contract_validation.json)
retains the first trajectory of each exactly matching pair, observation/action
names, action bounds, predictions, demand, reward and termination flags.

## Coverage

Both recovered scenarios were tested: `custom_alameda` (EV and synthetic tariff)
and `frozen_alameda` (without those extensions). The pinned source, data, model,
schemas and runtime settings were preserved. No dependency or scenario change
was required. The tested interface is flat, hourly, one building, deterministic
CPU inference; these results do not cover entity mode or subhourly simulation.

| Inclusive window bounds, in each scenario | Transitions per episode | Purpose |
| --- | ---: | --- |
| 0–48 | 48 | Winter, both HVAC signs, battery and EV actions |
| 4344–4392 | 48 | Summer, nonzero global offset |
| 8687–8759 | 72 | Year-end boundary and non-midnight start |
| 0–13 | 13 | Terminates before first prediction |
| 0–14 | 14 | Includes first prediction, but no HVAC action control |
| 0–15 | 15 | Includes first HVAC-controlled interval |

Each case is repeated after resetting the used environment, testing restoration
after actual mutations to thermal history, battery state and EV state.

## Findings

| Contract | Result |
| --- | --- |
| Observation layout | 44 custom channels; 35 frozen channels; unique names, correct vector dimensions |
| Observation values | Every exposed channel checked against its source or derived runtime series on reset and after every step |
| Observation bounds | No out-of-bound or nonfinite values in tested episodes |
| Action layout | Three custom actions; two frozen actions; unique names and expected bounds |
| Action validity | Declared endpoints and zero accepted by action space; below/above bounds, NaN and infinity rejected by action space |
| HVAC routing | Positive commands heat; negative commands cool, subject to the source HVAC mode; opposite demand is zero after warm-up |
| Battery routing | Positive/negative commands produce compatible charge/discharge energy-balance signs |
| Reset | Restores source temperature and HVAC demand arrays, initial stationary-battery SOC, zero recurrent state and empty LSTM buffer |
| Explicit same-seed replay | Exact equality of observations, actions, rewards, demands, battery balances and termination flags |
| Termination | Correct transition count, no unexpected truncation; stepping again after termination raises RuntimeError |
| Integrity | Pinned clean source and recovered artifact hashes verified; no vendor patch or source-data mutation |

The action-space rejection test checks the declared contract, not a claim that
every direct CityLearn call rejects malformed commands. Callers must validate
actions before execution, as the existing project rollout does. The test uses
valid alternating HVAC commands ±0.2, battery commands ±0.1, and EV command 0.5.
Checking ±1 against the space is not a physical maximum-power stress test.

## Warm-up timing

Local step numbers refer to the interval about to be controlled, captured before
`env.step`. Add the window start to obtain the global dataset row.

| Local controlled interval | LSTM forward pass | HVAC command changes demand |
| --- | --- | --- |
| 0–12 | No | No; retains source demand |
| 13 | First prediction, after the 14-slot buffer fills | No; still retains source demand |
| 14 onward | Yes | Yes, subject to HVAC mode |

A read-only PyTorch forward hook records actual inference calls. The loaded
model has lookback 13 and a 14-slot input buffer; its input matrix is 13×13.
Reset clears the buffer and both recurrent tensors, and keeps evaluation mode
enabled. A nonzero global start does not supply pre-window model history.

The existing rule—exclude local intervals 0–13 when evaluating an HVAC
intervention—therefore remains appropriate. At step 13 the model predicts from
the source HVAC demand, not the submitted HVAC command. This is a clarification
of observed behavior, not a new warm-up or scoring policy. Battery/EV actions
are not disabled by the HVAC warm-up, as the executed traces demonstrate.

## Observation and action semantics

Observations mix current exogenous data with prior completed-interval outcomes.
They must not all be labeled as measurements for one identical interval.

| Channel group | Verified source/timing and units |
| --- | --- |
| Calendar and weather, including supplied weather forecasts | Current local row mapped to `window_start + local_step`; dataset labels and source units |
| Synthetic tariff and its forecasts | Current row; arbitrary currency/kWh |
| Indoor temperature | Current temperature slot, °C; after prediction this exposes the latest controlled-interval prediction held into the next slot |
| Setpoints, deltas and comfort band | Current source/runtime slot; °C or temperature difference |
| Solar generation | Absolute runtime PV generation for current row; kWh per interval |
| Stationary-battery SOC | Previous completed interval, or index 0 at reset; fraction |
| Net and device electricity consumption | Previous completed interval, or initialized index 0 at reset; kWh per interval |
| EV connection and departure countdown | Current charger state; countdown in hourly steps |
| EV SOC | Current exogenous arrival SOC on arrival; previous completed interval otherwise; fraction |
| Disconnected EV fields | SOC/target −0.1, departure/capacity −1; connection 0 |

Action names are discovered from the loaded environment rather than assumed by
position. `cooling_or_heating_device` and `electrical_storage` span [−1, 1];
`electric_vehicle_storage_audit_charger` spans [0, 1]. The pinned implementation
scales battery commands by nominal power and interval duration; HVAC commands
scale the selected device nominal electrical power. The EV command scales
charger maximum charging power. Actual delivery remains subject to device
limits and efficiencies; P1.8 covers their broader physical accounting.

## Reproduction and limits

```powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_episode_contract.py
```

The initial validator run exposed a NumPy scalar serialization error when saving
the report after passing the runtime checks. Serialization was corrected and the
complete validator rerun successfully; the saved JSON is from a successful run.

This is an executable interface/reset audit, not seasonal response reproduction,
physical calibration, continuous-year determinism, native KPI validation or
proof of forecast availability. No civil timezone or interval-start/end mapping
was inferred. Future benchmark windows/configurations need corresponding checks.
P1.7 (winter/summer thermal-response reference reproduction) is next.
