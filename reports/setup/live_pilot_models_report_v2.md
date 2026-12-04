# Live-model pilot execution report v2

All five API pilots (Jev, GPT, Claude, DeepSeek, Gemini 3.8 Flash) have finished and each receipt's per-episode SHA-256 hashes were verified against the files on disk. The API-free houses campaign is reported separately in reports/experiments/houses_campaign_receipt.md.

Final continuation provenance: the checkout was observed at ff9693b after external changes. A completed Gemini text-model receipt and updated report helper were already present; this continuation verified all 60 paired-file hashes across five models and made no new API calls. Earlier pilot execution was observed at 0594fec. The campaign remains running; its packed receipt is an interim snapshot.

Development behaviour/cost pilot only; no held-out evaluation or general research claim. All differences are live minus scripted.

## Environment and provenance

- Initial commit: `b3f3178`; initial tests: 13 passed in 20.220 s on Python 3.11.9.
- At continuation, the checkout had externally advanced to `0594fec`. Requested tests repeated: 13 passed in 7.966 s. No code or Git state was changed by this execution assistant.
- Initial Git status: `?? agent/skills/`. At continuation, `reports/setup/model_connectivity.json` was also modified externally.
- HEMS_LLM_API_KEY was confirmed present in .env; its value was never displayed or copied.
- Preflight: 16 logical processors; 83,383,668,736 free bytes on A:. Houses campaign uses 15 workers.
- The initial network-enabled probe completed once. Observed console: Qwen/GPT/DeepSeek usable via responses, Claude usable via chat, Jev and Gemini TTS NOT USABLE. Its full receipt was replaced externally while the chat was paused; initial error details and latencies are unavailable.
- Current connectivity receipt below is externally produced evidence (UTC timestamp 2026-12-02T09:59:44.640854+00:00), not a newly executed probe in this continuation.
- Jev initially blocked by automatic approval review because its original probe failed. The user explicitly approved one Jev pilot at up to 230 calls after that rejection.
- Gemini TTS skipped: the current registry explicitly excludes it. The replacement Gemini text model (gemini-3.8-flash) was not in the original pilot commands. Its completed receipt was already present when this continuation resumed; its recorded results are included as existing evidence and its hashes were independently verified.
- Optional Qwen rerun skipped; existing Qwen pilot artifacts are historical and excluded from the new comparison.
- Part B paused after Claude recorded 58 HTTP 403 insufficient-quota errors and one unreachable (SSLEOFError) event. The user then confirmed the account was recharged and instructed continuation. DeepSeek was subsequently launched for its first pilot; Claude was not repeated. The SSL failure root cause is undetermined.
- DeepSeek recorded 12 intermittent "Model endpoint timed out" provider errors (about 45 s each; at most 4 per episode, never a sustained run) and 3 abstentions. The pilot finished without retry; affected hours used the deterministic fallback path. The root cause of the timeouts is not established. Its 12 per-episode SHA-256 hashes verified.
- All API pilots were run outside the sandbox with explicit --budget 230. None was retried. The API-free campaign ran concurrently; timings include possible CPU contention.

## Connectivity

| Model | Usable protocol | Attempt protocol | Latency (s) | Valid JSON choice | Error |
| --- | --- | --- | --- | --- | --- |
| gapgpt-qwen-3.6 | responses | responses | 2.940000 | True |  |
| gpt-6-luna | responses | responses | 3.170000 | True |  |
| claude-sonnet-5-5 | responses | responses | 30.470000 | True |  |
| gapgpt-deepseek-v4.1-flash | responses | responses | 4.120000 | True |  |
| gemini-3.8-flash | responses | responses | 4.730000 | True |  |

The separate pre-existing `jev_probe.json` records HTTP 200 for two systemone requests, latencies 1.59 s and 2.95 s, and a valid HEMS candidate choice. This is separate from the chat-protocol probe.

## typesafe/jev-1.14

Protocol: systemone; calls made: 216; refused: 0; budget: 230; wall time: 566.078 s.

Recorded input/output tokens: 206641 / 6842; 0 events have missing token metadata. Token sums are observed totals, not estimates of unreported usage.

### Paired outcomes

| Window | Scenario | Arm | Status | Model events | Event statuses | Fallback intervals | comfort_degree_hours | energy_cost_terminal_adjusted | ev_deadline_shortfalls_kwh | physical_violation_intervals | authority_violation_intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.337980 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.378678 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 2.390961 | 7.255436 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.218506 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.257812 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 3.469486 | 7.148567 | {"31": 0.0} | 0 | 0 |

### Choice agreement

95/108 hourly decisions agree (87.96%). Comparison uses exact decisions[].selection, including null; local hour 14 follows simulator warm-up. These are separate closed-loop trajectories, not fixed-state choice tests.

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | healthy | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | healthy | 16 | 4360 | battery_reserve | comfort_center | False |
| 4344 | healthy | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | healthy | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | healthy | 19 | 4363 | economic | economic | True |
| 4344 | healthy | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | healthy | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | ev_power | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | ev_power | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | ev_power | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | ev_power | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | ev_power | 19 | 4363 | economic | economic | True |
| 4344 | ev_power | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | ev_power | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 16 | 4360 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 17 | 4361 | comfort_center | battery_reserve | False |
| 4344 | cooling_capacity_035 | 18 | 4362 | comfort_center | battery_reserve | False |
| 4344 | cooling_capacity_035 | 19 | 4363 | economic | economic | True |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 21 | 4365 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 22 | 4366 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | healthy | 15 | 4527 | battery_reserve | comfort_center | False |
| 4512 | healthy | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | healthy | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | healthy | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | healthy | 19 | 4531 | economic | economic | True |
| 4512 | healthy | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | healthy | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | ev_power | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | ev_power | 16 | 4528 | battery_reserve | comfort_center | False |
| 4512 | ev_power | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | ev_power | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | ev_power | 19 | 4531 | economic | economic | True |
| 4512 | ev_power | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | ev_power | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 15 | 4527 | battery_reserve | comfort_center | False |
| 4512 | cooling_capacity_035 | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 17 | 4529 | comfort_center | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | comfort_center | battery_reserve | False |
| 4512 | cooling_capacity_035 | 19 | 4531 | economic | economic | True |
| 4512 | cooling_capacity_035 | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 31 | 4543 | battery_reserve | battery_reserve | True |

Every disagreement (13):

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | healthy | 16 | 4360 | battery_reserve | comfort_center | False |
| 4344 | ev_power | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 15 | 4359 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 16 | 4360 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 17 | 4361 | comfort_center | battery_reserve | False |
| 4344 | cooling_capacity_035 | 18 | 4362 | comfort_center | battery_reserve | False |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4512 | healthy | 15 | 4527 | battery_reserve | comfort_center | False |
| 4512 | ev_power | 16 | 4528 | battery_reserve | comfort_center | False |
| 4512 | cooling_capacity_035 | 15 | 4527 | battery_reserve | comfort_center | False |
| 4512 | cooling_capacity_035 | 17 | 4529 | comfort_center | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | comfort_center | battery_reserve | False |

### Reply quality and latency

| chosen | abstained | invalid_output | provider_unavailable |
| --- | --- | --- | --- |
| 216 | 0 | 0 | 0 |

| Call latency mean (s) | Median (s) | Max (s) | Recorded timed events |
| --- | --- | --- | --- |
| 2.274866 | 2.062500 | 9.187000 | 216 |

Latency uses event.elapsed_seconds (provider plus parsing/validation); budget-refused events are excluded. Calls lost to a failed episode cannot be reconstructed from event logs.

No non-chosen events.

### Exceptions

No episode exceptions recorded. Handled provider/reply errors are listed above; their tracebacks are not retained by the prepared workflow.

## gpt-6-luna

Protocol: responses; calls made: 216; refused: 0; budget: 230; wall time: 1072.281 s.

Recorded input/output tokens: 259279 / 17163; 0 events have missing token metadata. Token sums are observed totals, not estimates of unreported usage.

### Paired outcomes

| Window | Scenario | Arm | Status | Model events | Event statuses | Fallback intervals | comfort_degree_hours | energy_cost_terminal_adjusted | ev_deadline_shortfalls_kwh | physical_violation_intervals | authority_violation_intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.227995 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |

### Choice agreement

107/108 hourly decisions agree (99.07%). Comparison uses exact decisions[].selection, including null; local hour 14 follows simulator warm-up. These are separate closed-loop trajectories, not fixed-state choice tests.

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | healthy | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | healthy | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | healthy | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | healthy | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | healthy | 19 | 4363 | economic | economic | True |
| 4344 | healthy | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | healthy | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | ev_power | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | ev_power | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | ev_power | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | ev_power | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | ev_power | 19 | 4363 | economic | economic | True |
| 4344 | ev_power | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | ev_power | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 17 | 4361 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 18 | 4362 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 19 | 4363 | economic | economic | True |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 21 | 4365 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 22 | 4366 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | healthy | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | healthy | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | healthy | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | healthy | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | healthy | 19 | 4531 | economic | economic | True |
| 4512 | healthy | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | healthy | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | ev_power | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | ev_power | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | ev_power | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | ev_power | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | ev_power | 19 | 4531 | economic | economic | True |
| 4512 | ev_power | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | ev_power | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 17 | 4529 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 18 | 4530 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 19 | 4531 | economic | economic | True |
| 4512 | cooling_capacity_035 | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 31 | 4543 | battery_reserve | battery_reserve | True |

Every disagreement (1):

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |

### Reply quality and latency

| chosen | abstained | invalid_output | provider_unavailable |
| --- | --- | --- | --- |
| 216 | 0 | 0 | 0 |

| Call latency mean (s) | Median (s) | Max (s) | Recorded timed events |
| --- | --- | --- | --- |
| 4.734278 | 4.047000 | 23.984000 | 216 |

Latency uses event.elapsed_seconds (provider plus parsing/validation); budget-refused events are excluded. Calls lost to a failed episode cannot be reconstructed from event logs.

No non-chosen events.

### Exceptions

No episode exceptions recorded. Handled provider/reply errors are listed above; their tracebacks are not retained by the prepared workflow.

## claude-sonnet-5-5

Protocol: responses; calls made: 154; refused: 0; budget: 230; wall time: 871.656 s.

Recorded input/output tokens: 204232 / 25541; 59 events have missing token metadata. Token sums are observed totals, not estimates of unreported usage.

### Paired outcomes

| Window | Scenario | Arm | Status | Model events | Event statuses | Fallback intervals | comfort_degree_hours | energy_cost_terminal_adjusted | ev_deadline_shortfalls_kwh | physical_violation_intervals | authority_violation_intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 35 | {"chosen": 34, "abstained": 1} | 1 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 35 | {"chosen": 34, "abstained": 1} | 1 | 0.000000 | 7.637963 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 30 | {"abstained": 2, "chosen": 23, "provider_unavailable": 5} | 7 | 2.888306 | 7.488699 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 18 | {"provider_unavailable": 18} | 18 | 0.000000 | 11.640957 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 18 | {"provider_unavailable": 18} | 18 | 0.000000 | 9.560090 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 18 | {"provider_unavailable": 18} | 18 | 4.318846 | 11.519974 | {"31": 0.0} | 0 | 0 |

### Choice agreement

44/108 hourly decisions agree (40.74%). Comparison uses exact decisions[].selection, including null; local hour 14 follows simulator warm-up. These are separate closed-loop trajectories, not fixed-state choice tests.

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | healthy | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | healthy | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | healthy | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | healthy | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | healthy | 19 | 4363 | economic | economic | True |
| 4344 | healthy | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | healthy | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | healthy | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | ev_power | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | ev_power | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | ev_power | 17 | 4361 | None | comfort_center | False |
| 4344 | ev_power | 18 | 4362 | battery_reserve | comfort_center | False |
| 4344 | ev_power | 19 | 4363 | economic | economic | True |
| 4344 | ev_power | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | ev_power | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 14 | 4358 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 16 | 4360 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 17 | 4361 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 18 | 4362 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 19 | 4363 | economic | economic | True |
| 4344 | cooling_capacity_035 | 20 | 4364 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 21 | 4365 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 22 | 4366 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 27 | 4371 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 28 | 4372 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 29 | 4373 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 30 | 4374 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 31 | 4375 | None | battery_reserve | False |
| 4512 | healthy | 14 | 4526 | None | comfort_center | False |
| 4512 | healthy | 15 | 4527 | None | comfort_center | False |
| 4512 | healthy | 16 | 4528 | None | comfort_center | False |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 18 | 4530 | None | comfort_center | False |
| 4512 | healthy | 19 | 4531 | None | economic | False |
| 4512 | healthy | 20 | 4532 | None | battery_reserve | False |
| 4512 | healthy | 21 | 4533 | None | battery_reserve | False |
| 4512 | healthy | 22 | 4534 | None | comfort_center | False |
| 4512 | healthy | 23 | 4535 | None | battery_reserve | False |
| 4512 | healthy | 24 | 4536 | None | battery_reserve | False |
| 4512 | healthy | 25 | 4537 | None | battery_reserve | False |
| 4512 | healthy | 26 | 4538 | None | battery_reserve | False |
| 4512 | healthy | 27 | 4539 | None | battery_reserve | False |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 29 | 4541 | None | battery_reserve | False |
| 4512 | healthy | 30 | 4542 | None | battery_reserve | False |
| 4512 | healthy | 31 | 4543 | None | battery_reserve | False |
| 4512 | ev_power | 14 | 4526 | None | comfort_center | False |
| 4512 | ev_power | 15 | 4527 | None | comfort_center | False |
| 4512 | ev_power | 16 | 4528 | None | comfort_center | False |
| 4512 | ev_power | 17 | 4529 | None | comfort_center | False |
| 4512 | ev_power | 18 | 4530 | None | comfort_center | False |
| 4512 | ev_power | 19 | 4531 | None | economic | False |
| 4512 | ev_power | 20 | 4532 | None | battery_reserve | False |
| 4512 | ev_power | 21 | 4533 | None | battery_reserve | False |
| 4512 | ev_power | 22 | 4534 | None | comfort_center | False |
| 4512 | ev_power | 23 | 4535 | None | battery_reserve | False |
| 4512 | ev_power | 24 | 4536 | None | battery_reserve | False |
| 4512 | ev_power | 25 | 4537 | None | battery_reserve | False |
| 4512 | ev_power | 26 | 4538 | None | battery_reserve | False |
| 4512 | ev_power | 27 | 4539 | None | battery_reserve | False |
| 4512 | ev_power | 28 | 4540 | None | battery_reserve | False |
| 4512 | ev_power | 29 | 4541 | None | battery_reserve | False |
| 4512 | ev_power | 30 | 4542 | None | battery_reserve | False |
| 4512 | ev_power | 31 | 4543 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 14 | 4526 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 15 | 4527 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 16 | 4528 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 17 | 4529 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 19 | 4531 | None | economic | False |
| 4512 | cooling_capacity_035 | 20 | 4532 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 21 | 4533 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 22 | 4534 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 23 | 4535 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 24 | 4536 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 25 | 4537 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 27 | 4539 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 28 | 4540 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 29 | 4541 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 30 | 4542 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 31 | 4543 | None | battery_reserve | False |

Every disagreement (64):

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | ev_power | 17 | 4361 | None | comfort_center | False |
| 4344 | ev_power | 18 | 4362 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 14 | 4358 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 16 | 4360 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 27 | 4371 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 28 | 4372 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 29 | 4373 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 30 | 4374 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 31 | 4375 | None | battery_reserve | False |
| 4512 | healthy | 14 | 4526 | None | comfort_center | False |
| 4512 | healthy | 15 | 4527 | None | comfort_center | False |
| 4512 | healthy | 16 | 4528 | None | comfort_center | False |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 18 | 4530 | None | comfort_center | False |
| 4512 | healthy | 19 | 4531 | None | economic | False |
| 4512 | healthy | 20 | 4532 | None | battery_reserve | False |
| 4512 | healthy | 21 | 4533 | None | battery_reserve | False |
| 4512 | healthy | 22 | 4534 | None | comfort_center | False |
| 4512 | healthy | 23 | 4535 | None | battery_reserve | False |
| 4512 | healthy | 24 | 4536 | None | battery_reserve | False |
| 4512 | healthy | 25 | 4537 | None | battery_reserve | False |
| 4512 | healthy | 26 | 4538 | None | battery_reserve | False |
| 4512 | healthy | 27 | 4539 | None | battery_reserve | False |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 29 | 4541 | None | battery_reserve | False |
| 4512 | healthy | 30 | 4542 | None | battery_reserve | False |
| 4512 | healthy | 31 | 4543 | None | battery_reserve | False |
| 4512 | ev_power | 14 | 4526 | None | comfort_center | False |
| 4512 | ev_power | 15 | 4527 | None | comfort_center | False |
| 4512 | ev_power | 16 | 4528 | None | comfort_center | False |
| 4512 | ev_power | 17 | 4529 | None | comfort_center | False |
| 4512 | ev_power | 18 | 4530 | None | comfort_center | False |
| 4512 | ev_power | 19 | 4531 | None | economic | False |
| 4512 | ev_power | 20 | 4532 | None | battery_reserve | False |
| 4512 | ev_power | 21 | 4533 | None | battery_reserve | False |
| 4512 | ev_power | 22 | 4534 | None | comfort_center | False |
| 4512 | ev_power | 23 | 4535 | None | battery_reserve | False |
| 4512 | ev_power | 24 | 4536 | None | battery_reserve | False |
| 4512 | ev_power | 25 | 4537 | None | battery_reserve | False |
| 4512 | ev_power | 26 | 4538 | None | battery_reserve | False |
| 4512 | ev_power | 27 | 4539 | None | battery_reserve | False |
| 4512 | ev_power | 28 | 4540 | None | battery_reserve | False |
| 4512 | ev_power | 29 | 4541 | None | battery_reserve | False |
| 4512 | ev_power | 30 | 4542 | None | battery_reserve | False |
| 4512 | ev_power | 31 | 4543 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 14 | 4526 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 15 | 4527 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 16 | 4528 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 17 | 4529 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 19 | 4531 | None | economic | False |
| 4512 | cooling_capacity_035 | 20 | 4532 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 21 | 4533 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 22 | 4534 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 23 | 4535 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 24 | 4536 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 25 | 4537 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 27 | 4539 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 28 | 4540 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 29 | 4541 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 30 | 4542 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 31 | 4543 | None | battery_reserve | False |

### Reply quality and latency

| chosen | abstained | invalid_output | provider_unavailable |
| --- | --- | --- | --- |
| 91 | 4 | 0 | 59 |

| Call latency mean (s) | Median (s) | Max (s) | Recorded timed events |
| --- | --- | --- | --- |
| 5.385740 | 4.039000 | 39.578000 | 154 |

Latency uses event.elapsed_seconds (provider plus parsing/validation); budget-refused events are excluded. Calls lost to a failed episode cannot be reconstructed from event logs.

| Window | Scenario | Step | Point | Status | error_type | error_detail | reply_fenced | reply_excerpt |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 4373 | D1 | abstained | None | None | False | None |
| 4344 | ev_power | 4361 | D1 | abstained | None | None | False | None |
| 4344 | cooling_capacity_035 | 4358 | D1 | abstained | None | None | False | None |
| 4344 | cooling_capacity_035 | 4360 | D1 | abstained | None | None | False | None |
| 4344 | cooling_capacity_035 | 4371 | D5 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007530 (request id: 202612022119187795604708268d9d6PjVP | False | None |
| 4344 | cooling_capacity_035 | 4372 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007604 (request id: 202612022119202758755338268d9d6W4aR | False | None |
| 4344 | cooling_capacity_035 | 4373 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007584 (request id: 202612022119221172633508268d9d6YmAT | False | None |
| 4344 | cooling_capacity_035 | 4374 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007558 (request id: 202612022119233127633938268d9d6SNYr | False | None |
| 4344 | cooling_capacity_035 | 4375 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007584 (request id: 202612022119245618214908268d9d6cKgH | False | None |
| 4512 | healthy | 4526 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007112 (request id: 202612022119269124165008268d9d6UG15 | False | None |
| 4512 | healthy | 4527 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007602 (request id: 202612022119281138820228268d9d6M424 | False | None |
| 4512 | healthy | 4528 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007622 (request id: 202612022119294063915558268d9d6WB29 | False | None |
| 4512 | healthy | 4529 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007972 (request id: 202612022119309347086558268d9d6CJ8G | False | None |
| 4512 | healthy | 4530 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007956 (request id: 202612022119323381750238268d9d6N1Ga | False | None |
| 4512 | healthy | 4531 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.008318 (request id: 202612022119336410024768268d9d60ZJP | False | None |
| 4512 | healthy | 4532 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007526 (request id: 202612022119349461694538268d9d6tzUS | False | None |
| 4512 | healthy | 4533 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007410 (request id: 202612022119362627422288268d9d6XiIl | False | None |
| 4512 | healthy | 4534 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007702 (request id: 202612022119376927020018268d9d67PQb | False | None |
| 4512 | healthy | 4535 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007570 (request id: 202612022119389519836068268d9d6o8Dp | False | None |
| 4512 | healthy | 4536 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007594 (request id: 202612022119403366172208268d9d6xUnc | False | None |
| 4512 | healthy | 4537 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007596 (request id: 202612022119419343216698268d9d6oDyq | False | None |
| 4512 | healthy | 4538 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007582 (request id: 202612022119435043521728268d9d6fVn6 | False | None |
| 4512 | healthy | 4539 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007554 (request id: 202612022119446896868488268d9d6Zt3b | False | None |
| 4512 | healthy | 4540 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007556 (request id: 202612022119463761372378268d9d6790I | False | None |
| 4512 | healthy | 4541 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007542 (request id: 202612022119477167633708268d9d6Q2yR | False | None |
| 4512 | healthy | 4542 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007548 (request id: 202612022119491383755838268d9d661kw | False | None |
| 4512 | healthy | 4543 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007544 (request id: 202612022119508816310338268d9d6lCNJ | False | None |
| 4512 | ev_power | 4526 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007112 (request id: 202612022119531225547868268d9d691zy | False | None |
| 4512 | ev_power | 4527 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007602 (request id: 202612022119544179473958268d9d6iwgR | False | None |
| 4512 | ev_power | 4528 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007622 (request id: 202612022119557067154608268d9d611Ym | False | None |
| 4512 | ev_power | 4529 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007972 (request id: 202612022119570536330218268d9d6K7NS | False | None |
| 4512 | ev_power | 4530 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007866 (request id: 202612022119584096538948268d9d6zaFg | False | None |
| 4512 | ev_power | 4531 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.008290 (request id: 202612022119599883050358268d9d6ImsG | False | None |
| 4512 | ev_power | 4532 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007478 (request id: 202612022120013619791918268d9d642U6 | False | None |
| 4512 | ev_power | 4533 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007486 (request id: 202612022120028654804568268d9d6bB9w | False | None |
| 4512 | ev_power | 4534 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007472 (request id: 202612022120040812214088268d9d6hslN | False | None |
| 4512 | ev_power | 4535 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007384 (request id: 202612022120054949951178268d9d64XSL | False | None |
| 4512 | ev_power | 4536 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007398 (request id: 202612022120069894085628268d9d62so4 | False | None |
| 4512 | ev_power | 4537 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007580 (request id: 202612022120086501549318268d9d6hy91 | False | None |
| 4512 | ev_power | 4538 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007530 (request id: 202612022120104295627708268d9d6ns8D | False | None |
| 4512 | ev_power | 4539 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007576 (request id: 202612022120119905057588268d9d6iaxZ | False | None |
| 4512 | ev_power | 4540 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007554 (request id: 202612022120131528803678268d9d6vDoY | False | None |
| 4512 | ev_power | 4541 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007556 (request id: 202612022120144660122148268d9d6Bax9 | False | None |
| 4512 | ev_power | 4542 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007626 (request id: 202612022120165252411028268d9d6NLrb | False | None |
| 4512 | ev_power | 4543 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007526 (request id: 202612022120184583532858268d9d6CNIm | False | None |
| 4512 | cooling_capacity_035 | 4526 | D1 | provider_unavailable | ProviderError | Model endpoint unreachable (SSLEOFError) | False | None |
| 4512 | cooling_capacity_035 | 4527 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007602 (request id: 202612022121017435972568268d9d6GmD9 | False | None |
| 4512 | cooling_capacity_035 | 4528 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007622 (request id: 202612022121031013428068268d9d6LXdO | False | None |
| 4512 | cooling_capacity_035 | 4529 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007820 (request id: 202612022121040393422448268d9d6eY5w | False | None |
| 4512 | cooling_capacity_035 | 4530 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007822 (request id: 202612022121051466275068268d9d6yg78 | False | None |
| 4512 | cooling_capacity_035 | 4531 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.008172 (request id: 202612022121064826138628268d9d6Ug3O | False | None |
| 4512 | cooling_capacity_035 | 4532 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007370 (request id: 202612022121075634372148268d9d6ggbW | False | None |
| 4512 | cooling_capacity_035 | 4533 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007382 (request id: 202612022121085561775768268d9d65NCT | False | None |
| 4512 | cooling_capacity_035 | 4534 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007620 (request id: 202612022121097199536678268d9d64DL6 | False | None |
| 4512 | cooling_capacity_035 | 4535 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007632 (request id: 202612022121110330016348268d9d6koZd | False | None |
| 4512 | cooling_capacity_035 | 4536 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007560 (request id: 202612022121120058344258268d9d6Fdo6 | False | None |
| 4512 | cooling_capacity_035 | 4537 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007616 (request id: 202612022121130540348438268d9d6E3I9 | False | None |
| 4512 | cooling_capacity_035 | 4538 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007574 (request id: 202612022121141269217908268d9d6FmmC | False | None |
| 4512 | cooling_capacity_035 | 4539 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007570 (request id: 202612022121153277155398268d9d6Lw0u | False | None |
| 4512 | cooling_capacity_035 | 4540 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007576 (request id: 202612022121163324206518268d9d6d4od | False | None |
| 4512 | cooling_capacity_035 | 4541 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007614 (request id: 202612022121173492254058268d9d6MXUL | False | None |
| 4512 | cooling_capacity_035 | 4542 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007540 (request id: 202612022121185081939638268d9d6d41M | False | None |
| 4512 | cooling_capacity_035 | 4543 | D1 | provider_unavailable | ProviderError | Model endpoint returned HTTP 403: {"error":{"message":"pre-consume quota failed, remaining user quota: ＄0.005936, required pre-consume quota: ＄0.007570 (request id: 202612022121198376261608268d9d6F3YN | False | None |

### Exceptions

No episode exceptions recorded. Handled provider/reply errors are listed above; their tracebacks are not retained by the prepared workflow.

## gapgpt-deepseek-v4.1-flash

Protocol: responses; calls made: 201; refused: 0; budget: 230; wall time: 1941.672 s.

Recorded input/output tokens: 247149 / 32370; 12 events have missing token metadata. Token sums are observed totals, not estimates of unreported usage.

### Paired outcomes

| Window | Scenario | Arm | Status | Model events | Event statuses | Fallback intervals | comfort_degree_hours | energy_cost_terminal_adjusted | ev_deadline_shortfalls_kwh | physical_violation_intervals | authority_violation_intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 34 | {"chosen": 32, "abstained": 1, "provider_unavailable": 1} | 2 | 0.000000 | 7.342193 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 34 | {"chosen": 32, "provider_unavailable": 2} | 2 | 0.000000 | 7.376873 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 35 | {"chosen": 34, "provider_unavailable": 1} | 1 | 2.739100 | 7.227995 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 32 | {"chosen": 28, "provider_unavailable": 4} | 4 | 0.000000 | 8.085980 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 33 | {"chosen": 30, "provider_unavailable": 3} | 3 | 0.000000 | 7.682152 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 33 | {"chosen": 30, "abstained": 2, "provider_unavailable": 1} | 3 | 3.902786 | 8.314918 | {"31": 0.0} | 0 | 0 |

### Choice agreement

92/108 hourly decisions agree (85.19%). Comparison uses exact decisions[].selection, including null; local hour 14 follows simulator warm-up. These are separate closed-loop trajectories, not fixed-state choice tests.

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | healthy | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | healthy | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | healthy | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | healthy | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | healthy | 19 | 4363 | economic | economic | True |
| 4344 | healthy | 20 | 4364 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | healthy | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 27 | 4371 | None | battery_reserve | False |
| 4344 | healthy | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | healthy | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | ev_power | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | ev_power | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | ev_power | 17 | 4361 | comfort_center | comfort_center | True |
| 4344 | ev_power | 18 | 4362 | comfort_center | comfort_center | True |
| 4344 | ev_power | 19 | 4363 | economic | economic | True |
| 4344 | ev_power | 20 | 4364 | None | battery_reserve | False |
| 4344 | ev_power | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | ev_power | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 25 | 4369 | None | battery_reserve | False |
| 4344 | ev_power | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 14 | 4358 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 16 | 4360 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 17 | 4361 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 18 | 4362 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 19 | 4363 | economic | economic | True |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 21 | 4365 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 22 | 4366 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 29 | 4373 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 31 | 4375 | None | battery_reserve | False |
| 4512 | healthy | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | healthy | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | healthy | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | healthy | 19 | 4531 | economic | economic | True |
| 4512 | healthy | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | healthy | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 25 | 4537 | None | battery_reserve | False |
| 4512 | healthy | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 30 | 4542 | None | battery_reserve | False |
| 4512 | healthy | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | ev_power | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | ev_power | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | ev_power | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | ev_power | 18 | 4530 | None | comfort_center | False |
| 4512 | ev_power | 19 | 4531 | economic | economic | True |
| 4512 | ev_power | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | ev_power | 23 | 4535 | None | battery_reserve | False |
| 4512 | ev_power | 24 | 4536 | None | battery_reserve | False |
| 4512 | ev_power | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 26 | 4538 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 17 | 4529 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 18 | 4530 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 19 | 4531 | None | economic | False |
| 4512 | cooling_capacity_035 | 20 | 4532 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 31 | 4543 | battery_reserve | battery_reserve | True |

Every disagreement (16):

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 27 | 4371 | None | battery_reserve | False |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | ev_power | 20 | 4364 | None | battery_reserve | False |
| 4344 | ev_power | 25 | 4369 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 31 | 4375 | None | battery_reserve | False |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 25 | 4537 | None | battery_reserve | False |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 30 | 4542 | None | battery_reserve | False |
| 4512 | ev_power | 18 | 4530 | None | comfort_center | False |
| 4512 | ev_power | 23 | 4535 | None | battery_reserve | False |
| 4512 | ev_power | 24 | 4536 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 19 | 4531 | None | economic | False |
| 4512 | cooling_capacity_035 | 20 | 4532 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |

### Reply quality and latency

| chosen | abstained | invalid_output | provider_unavailable |
| --- | --- | --- | --- |
| 186 | 3 | 0 | 12 |

| Call latency mean (s) | Median (s) | Max (s) | Recorded timed events |
| --- | --- | --- | --- |
| 9.299438 | 5.609000 | 46.093000 | 201 |

Latency uses event.elapsed_seconds (provider plus parsing/validation); budget-refused events are excluded. Calls lost to a failed episode cannot be reconstructed from event logs.

| Window | Scenario | Step | Point | Status | error_type | error_detail | reply_fenced | reply_excerpt |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 4371 | D1 | abstained | None | None | False | None |
| 4344 | healthy | 4373 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | ev_power | 4364 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | ev_power | 4369 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4375 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4529 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4537 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4540 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4542 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | ev_power | 4530 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | ev_power | 4535 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | ev_power | 4536 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | cooling_capacity_035 | 4531 | D1 | abstained | None | None | False | None |
| 4512 | cooling_capacity_035 | 4532 | D1 | abstained | None | None | False | None |
| 4512 | cooling_capacity_035 | 4538 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |

### Exceptions

No episode exceptions recorded. Handled provider/reply errors are listed above; their tracebacks are not retained by the prepared workflow.

## gemini-3.8-flash

Protocol: responses; calls made: 160; refused: 0; budget: 230; wall time: 2443.781 s.

Recorded input/output tokens: 211544 / 204412; 11 events have missing token metadata. Token sums are observed totals, not estimates of unreported usage.

### Paired outcomes

| Window | Scenario | Arm | Status | Model events | Event statuses | Fallback intervals | comfort_degree_hours | energy_cost_terminal_adjusted | ev_deadline_shortfalls_kwh | physical_violation_intervals | authority_violation_intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 21 | {"abstained": 15, "chosen": 6} | 15 | 0.000000 | 9.564946 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 31 | {"abstained": 4, "chosen": 25, "provider_unavailable": 2} | 6 | 0.000000 | 7.905373 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 24 | {"abstained": 7, "chosen": 12, "provider_unavailable": 5} | 12 | 3.124361 | 10.679781 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 26 | {"chosen": 16, "abstained": 9, "provider_unavailable": 1} | 10 | 0.000000 | 10.093489 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 32 | {"chosen": 28, "abstained": 3, "provider_unavailable": 1} | 4 | 0.000000 | 8.008581 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 26 | {"abstained": 8, "provider_unavailable": 2, "chosen": 16} | 10 | 4.318846 | 9.361170 | {"31": 0.0} | 0 | 0 |

### Choice agreement

49/108 hourly decisions agree (45.37%). Comparison uses exact decisions[].selection, including null; local hour 14 follows simulator warm-up. These are separate closed-loop trajectories, not fixed-state choice tests.

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | None | comfort_center | False |
| 4344 | healthy | 15 | 4359 | None | comfort_center | False |
| 4344 | healthy | 16 | 4360 | None | comfort_center | False |
| 4344 | healthy | 17 | 4361 | None | comfort_center | False |
| 4344 | healthy | 18 | 4362 | None | comfort_center | False |
| 4344 | healthy | 19 | 4363 | economic | economic | True |
| 4344 | healthy | 20 | 4364 | None | battery_reserve | False |
| 4344 | healthy | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | healthy | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | healthy | 23 | 4367 | None | battery_reserve | False |
| 4344 | healthy | 24 | 4368 | None | battery_reserve | False |
| 4344 | healthy | 25 | 4369 | None | battery_reserve | False |
| 4344 | healthy | 26 | 4370 | None | battery_reserve | False |
| 4344 | healthy | 27 | 4371 | None | battery_reserve | False |
| 4344 | healthy | 28 | 4372 | None | battery_reserve | False |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | healthy | 30 | 4374 | None | battery_reserve | False |
| 4344 | healthy | 31 | 4375 | None | battery_reserve | False |
| 4344 | ev_power | 14 | 4358 | None | comfort_center | False |
| 4344 | ev_power | 15 | 4359 | comfort_center | comfort_center | True |
| 4344 | ev_power | 16 | 4360 | None | comfort_center | False |
| 4344 | ev_power | 17 | 4361 | None | comfort_center | False |
| 4344 | ev_power | 18 | 4362 | battery_reserve | comfort_center | False |
| 4344 | ev_power | 19 | 4363 | economic | economic | True |
| 4344 | ev_power | 20 | 4364 | None | battery_reserve | False |
| 4344 | ev_power | 21 | 4365 | comfort_center | comfort_center | True |
| 4344 | ev_power | 22 | 4366 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 23 | 4367 | None | battery_reserve | False |
| 4344 | ev_power | 24 | 4368 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 25 | 4369 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 26 | 4370 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 29 | 4373 | None | battery_reserve | False |
| 4344 | ev_power | 30 | 4374 | battery_reserve | battery_reserve | True |
| 4344 | ev_power | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 14 | 4358 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 15 | 4359 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 16 | 4360 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 17 | 4361 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 18 | 4362 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 19 | 4363 | None | economic | False |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 21 | 4365 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 22 | 4366 | comfort_center | comfort_center | True |
| 4344 | cooling_capacity_035 | 23 | 4367 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 24 | 4368 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 25 | 4369 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 26 | 4370 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 27 | 4371 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 28 | 4372 | battery_reserve | battery_reserve | True |
| 4344 | cooling_capacity_035 | 29 | 4373 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 30 | 4374 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 31 | 4375 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | healthy | 15 | 4527 | comfort_center | comfort_center | True |
| 4512 | healthy | 16 | 4528 | None | comfort_center | False |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 18 | 4530 | None | comfort_center | False |
| 4512 | healthy | 19 | 4531 | economic | economic | True |
| 4512 | healthy | 20 | 4532 | None | battery_reserve | False |
| 4512 | healthy | 21 | 4533 | None | battery_reserve | False |
| 4512 | healthy | 22 | 4534 | None | comfort_center | False |
| 4512 | healthy | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 26 | 4538 | None | battery_reserve | False |
| 4512 | healthy | 27 | 4539 | None | battery_reserve | False |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 29 | 4541 | None | battery_reserve | False |
| 4512 | healthy | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | healthy | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 14 | 4526 | comfort_center | comfort_center | True |
| 4512 | ev_power | 15 | 4527 | None | comfort_center | False |
| 4512 | ev_power | 16 | 4528 | comfort_center | comfort_center | True |
| 4512 | ev_power | 17 | 4529 | comfort_center | comfort_center | True |
| 4512 | ev_power | 18 | 4530 | comfort_center | comfort_center | True |
| 4512 | ev_power | 19 | 4531 | None | economic | False |
| 4512 | ev_power | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | ev_power | 23 | 4535 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 24 | 4536 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 25 | 4537 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 26 | 4538 | None | battery_reserve | False |
| 4512 | ev_power | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 28 | 4540 | None | battery_reserve | False |
| 4512 | ev_power | 29 | 4541 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | ev_power | 31 | 4543 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 14 | 4526 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 15 | 4527 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 16 | 4528 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 17 | 4529 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 19 | 4531 | economic | economic | True |
| 4512 | cooling_capacity_035 | 20 | 4532 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 21 | 4533 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 22 | 4534 | comfort_center | comfort_center | True |
| 4512 | cooling_capacity_035 | 23 | 4535 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 24 | 4536 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 25 | 4537 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 27 | 4539 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 28 | 4540 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 29 | 4541 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 30 | 4542 | battery_reserve | battery_reserve | True |
| 4512 | cooling_capacity_035 | 31 | 4543 | battery_reserve | battery_reserve | True |

Every disagreement (59):

| Window | Scenario | Local hour | Dataset step | Live selection | Scripted selection | Agree |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 14 | 4358 | None | comfort_center | False |
| 4344 | healthy | 15 | 4359 | None | comfort_center | False |
| 4344 | healthy | 16 | 4360 | None | comfort_center | False |
| 4344 | healthy | 17 | 4361 | None | comfort_center | False |
| 4344 | healthy | 18 | 4362 | None | comfort_center | False |
| 4344 | healthy | 20 | 4364 | None | battery_reserve | False |
| 4344 | healthy | 23 | 4367 | None | battery_reserve | False |
| 4344 | healthy | 24 | 4368 | None | battery_reserve | False |
| 4344 | healthy | 25 | 4369 | None | battery_reserve | False |
| 4344 | healthy | 26 | 4370 | None | battery_reserve | False |
| 4344 | healthy | 27 | 4371 | None | battery_reserve | False |
| 4344 | healthy | 28 | 4372 | None | battery_reserve | False |
| 4344 | healthy | 29 | 4373 | None | battery_reserve | False |
| 4344 | healthy | 30 | 4374 | None | battery_reserve | False |
| 4344 | healthy | 31 | 4375 | None | battery_reserve | False |
| 4344 | ev_power | 14 | 4358 | None | comfort_center | False |
| 4344 | ev_power | 16 | 4360 | None | comfort_center | False |
| 4344 | ev_power | 17 | 4361 | None | comfort_center | False |
| 4344 | ev_power | 18 | 4362 | battery_reserve | comfort_center | False |
| 4344 | ev_power | 20 | 4364 | None | battery_reserve | False |
| 4344 | ev_power | 23 | 4367 | None | battery_reserve | False |
| 4344 | ev_power | 29 | 4373 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 14 | 4358 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 15 | 4359 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 16 | 4360 | None | comfort_center | False |
| 4344 | cooling_capacity_035 | 17 | 4361 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 18 | 4362 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 19 | 4363 | None | economic | False |
| 4344 | cooling_capacity_035 | 20 | 4364 | battery_reserve | comfort_center | False |
| 4344 | cooling_capacity_035 | 21 | 4365 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 24 | 4368 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 25 | 4369 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 26 | 4370 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 29 | 4373 | None | battery_reserve | False |
| 4344 | cooling_capacity_035 | 30 | 4374 | None | battery_reserve | False |
| 4512 | healthy | 16 | 4528 | None | comfort_center | False |
| 4512 | healthy | 17 | 4529 | None | comfort_center | False |
| 4512 | healthy | 18 | 4530 | None | comfort_center | False |
| 4512 | healthy | 20 | 4532 | None | battery_reserve | False |
| 4512 | healthy | 21 | 4533 | None | battery_reserve | False |
| 4512 | healthy | 22 | 4534 | None | comfort_center | False |
| 4512 | healthy | 26 | 4538 | None | battery_reserve | False |
| 4512 | healthy | 27 | 4539 | None | battery_reserve | False |
| 4512 | healthy | 28 | 4540 | None | battery_reserve | False |
| 4512 | healthy | 29 | 4541 | None | battery_reserve | False |
| 4512 | ev_power | 15 | 4527 | None | comfort_center | False |
| 4512 | ev_power | 19 | 4531 | None | economic | False |
| 4512 | ev_power | 26 | 4538 | None | battery_reserve | False |
| 4512 | ev_power | 28 | 4540 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 14 | 4526 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 15 | 4527 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 16 | 4528 | None | comfort_center | False |
| 4512 | cooling_capacity_035 | 17 | 4529 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 18 | 4530 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 23 | 4535 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 24 | 4536 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 25 | 4537 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 26 | 4538 | None | battery_reserve | False |
| 4512 | cooling_capacity_035 | 29 | 4541 | None | battery_reserve | False |

### Reply quality and latency

| chosen | abstained | invalid_output | provider_unavailable |
| --- | --- | --- | --- |
| 103 | 46 | 0 | 11 |

| Call latency mean (s) | Median (s) | Max (s) | Recorded timed events |
| --- | --- | --- | --- |
| 15.125481 | 11.899000 | 45.750000 | 160 |

Latency uses event.elapsed_seconds (provider plus parsing/validation); budget-refused events are excluded. Calls lost to a failed episode cannot be reconstructed from event logs.

| Window | Scenario | Step | Point | Status | error_type | error_detail | reply_fenced | reply_excerpt |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 4358 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4359 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4360 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4361 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4362 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4364 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4367 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4368 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4369 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4370 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4371 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4372 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4373 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4374 | D1 | abstained | None | None | True | None |
| 4344 | healthy | 4375 | D1 | abstained | None | None | True | None |
| 4344 | ev_power | 4358 | D1 | abstained | None | None | True | None |
| 4344 | ev_power | 4360 | D1 | abstained | None | None | False | None |
| 4344 | ev_power | 4361 | D1 | abstained | None | None | True | None |
| 4344 | ev_power | 4364 | D1 | abstained | None | None | True | None |
| 4344 | ev_power | 4367 | D5 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | ev_power | 4373 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4358 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4359 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4360 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4361 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4362 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4363 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4365 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4368 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4369 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4370 | D1 | abstained | None | None | True | None |
| 4344 | cooling_capacity_035 | 4373 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4344 | cooling_capacity_035 | 4374 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4528 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4529 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4530 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4532 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | healthy | 4533 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4534 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4538 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4539 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4540 | D1 | abstained | None | None | True | None |
| 4512 | healthy | 4541 | D1 | abstained | None | None | True | None |
| 4512 | ev_power | 4527 | D1 | abstained | None | None | True | None |
| 4512 | ev_power | 4531 | D1 | abstained | None | None | True | None |
| 4512 | ev_power | 4538 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | ev_power | 4540 | D1 | abstained | None | None | False | None |
| 4512 | cooling_capacity_035 | 4526 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4527 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4528 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4529 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | cooling_capacity_035 | 4530 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4535 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4536 | D1 | provider_unavailable | ProviderError | Model endpoint timed out | False | None |
| 4512 | cooling_capacity_035 | 4537 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4538 | D1 | abstained | None | None | True | None |
| 4512 | cooling_capacity_035 | 4541 | D1 | abstained | None | None | True | None |

### Exceptions

No episode exceptions recorded. Handled provider/reply errors are listed above; their tracebacks are not retained by the prepared workflow.

## Cross-model summary

| Model | Calls | Mean adjusted cost difference | Mean comfort difference (degree-hours) | Agreement % | Invalid % of recorded events | Median latency (s) | Recorded total tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| typesafe/jev-1.14 | 216 | 0.009242 | -0.130240 | 87.962963 | 0.000000 | 2.062500 | 213483 |
| gpt-6-luna | 216 | -0.000200 | 0.000000 | 99.074074 | 0.000000 | 4.047000 | 276442 |
| claude-sonnet-5-5 | 154 | 1.941427 | 0.094211 | 40.740741 | 0.000000 | 4.039000 | 229773 |
| gapgpt-deepseek-v4.1-flash | 201 | 0.414764 | 0.000000 | 85.185185 | 0.000000 | 5.609000 | 279519 |
| gemini-3.8-flash | 160 | 2.011969 | 0.133554 | 45.370370 | 0.000000 | 11.899000 | 415956 |

Unweighted means use completed matched window/scenario pairs. Monetary API cost is unavailable. Token totals exclude missing metadata. Cached scripted arms were reused by the prepared script; their source commit is not recorded, so code-version equivalence is unverified.

## Problems and proposed fixes (not applied)

Claude recorded 58 quota-related HTTP 403 failures and one unreachable SSLEOFError. The provider reported remaining quota 0.005936, below the requested per-call reservation. This is a provider/account limitation, not evidence that Claude could not make valid decisions. The user subsequently reported replenishing the quota; the assistant did not modify the account or rerun Claude. The SSL error root cause is not established. Claude aggregate outcomes include deterministic fallback after these failures and must not be interpreted as a pure model-quality comparison.

DeepSeek recorded 12 endpoint timeouts and 3 contract-valid null-choice abstentions. The cause of the abstentions is not established by these records. Its aggregates include fallback behaviour and cannot be read as a pure model-quality comparison.

Gemini 3.8 Flash abstained on 46 of 160 events (28.8%). Each abstention is a contract-valid reply (correct request_id, explicit "choice": null, which the prompt permits), not a parse failure; 44 of 46 were Markdown-fenced, which the parser accepts (87 chosen replies were fenced too). Abstentions used a median 1,812 output tokens and 16.5 s versus 452 tokens and 5.8 s for chosen replies, which does not establish why the model abstained; extended deliberation would be an inference, not an observed internal process. It also recorded 11 endpoint timeouts (~45 s). Abstained and timed-out hours used the deterministic fallback, so Gemini aggregates largely reflect fallback behaviour and are not a pure model-quality comparison. A prompt that discourages null when a safe offered choice exists would be a separate, predeclared change (not applied).

The probe writes its receipt only after all models finish, so a DNS/unreachable failure cannot be observed from the current console before subsequent attempts. Proposed fail-fast change (not applied):

```diff
--- a/scripts/simulation/probe_models.py
+++ b/scripts/simulation/probe_models.py
@@
         attempts = [try_model(entry['id'], 'responses', registry['base_url'], key)]
+        if any(word in attempts[-1].get('error', '') for word in ('DNS resolution failed', 'unreachable')):
+            raise SystemExit(attempts[-1]['error'])
         if not (attempts[0]['ok'] and attempts[0].get('valid_choice')):
             attempts.append(try_model(entry['id'], 'chat', registry['base_url'], key))
+            if any(word in attempts[-1].get('error', '') for word in ('DNS resolution failed', 'unreachable')):
+                raise SystemExit(attempts[-1]['error'])
```

Cached scripted results have content hashes but no source-commit validation. Proposed minimum provenance addition for new receipts (not applied; existing cached files still require separate provenance validation):

```diff
--- a/scripts/simulation/pilot_live_home.py
+++ b/scripts/simulation/pilot_live_home.py
@@
 import traceback
+import subprocess
@@
     receipt = dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(), model=model,
+                   source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
```

Provider failures do not retain tracebacks and may omit usage metadata; neither can be reconstructed after execution. No diagnostic, transport, or scientific code was changed.
