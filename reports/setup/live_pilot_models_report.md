# Live-model pilot execution report

Execution date: 2026-12-02 (Asia/Tehran). Development behaviour/cost pilot only; not a final research comparison. Differences below are live minus scripted. No test split was used.

## Environment and preflight

- Commit: `edf143a` — Model-agnostic live pilot: model registry, connectivity/protocol probe, --model/--protocol.
- Python: 3.11.9, repository `.venv`.
- Requested unittest command: 6 tests passed in 16.829 seconds; exit code 0.
- `HEMS_LLM_API_KEY` presence in `.env`: confirmed; value was not displayed or copied.
- Initial `git status --short`: `?? agent/skills/` (pre-existing). No Git mutation commands were used.
- Connectivity probe executed once: 12 attempted calls, all reported endpoint unreachable. No probe retry.
- Network diagnosis: sandbox `Test-NetConnection api.gapgpt.ir -Port 443` reported DNS resolution failure/False; the same check outside the sandbox returned True. Sandbox networking is the inferred cause of probe failures; no model-specific incompatibility was established.
- Primary pilot executed once outside the sandbox with the requested command, default budget 230. Because no usable protocol was recorded, the script fell back to the configured Responses protocol. Other models skipped according to the required connectivity gate.

## Connectivity

| Model | Usable protocol | Attempt protocol | Latency (s) | Valid JSON choice | Error |
| --- | --- | --- | --- | --- | --- |
| gapgpt-qwen-3.6 | NOT USABLE | responses | 0.08 | unavailable | ProviderError: Model endpoint unreachable |
| gapgpt-qwen-3.6 | NOT USABLE | chat | 0.03 | unavailable | ProviderError: Model endpoint unreachable |
| typesafe/jev-1.14 | NOT USABLE | responses | 0.03 | unavailable | ProviderError: Model endpoint unreachable |
| typesafe/jev-1.14 | NOT USABLE | chat | 0.03 | unavailable | ProviderError: Model endpoint unreachable |
| gpt-6-luna | NOT USABLE | responses | 0.05 | unavailable | ProviderError: Model endpoint unreachable |
| gpt-6-luna | NOT USABLE | chat | 0.05 | unavailable | ProviderError: Model endpoint unreachable |
| gemini-3.8-flash-tts | NOT USABLE | responses | 0.05 | unavailable | ProviderError: Model endpoint unreachable |
| gemini-3.8-flash-tts | NOT USABLE | chat | 0.05 | unavailable | ProviderError: Model endpoint unreachable |
| claude-sonnet-5-5 | NOT USABLE | responses | 0.03 | unavailable | ProviderError: Model endpoint unreachable |
| claude-sonnet-5-5 | NOT USABLE | chat | 0.06 | unavailable | ProviderError: Model endpoint unreachable |
| gapgpt-deepseek-v4.1-flash | NOT USABLE | responses | 0.03 | unavailable | ProviderError: Model endpoint unreachable |
| gapgpt-deepseek-v4.1-flash | NOT USABLE | chat | 0.03 | unavailable | ProviderError: Model endpoint unreachable |

## Primary model: gapgpt-qwen-3.6

Calls made: 216; refused over budget: 0; budget: 230; protocol: responses; wall time: 708.516 seconds.

Recorded input/output tokens: 291227/16547. These are sums of available event usage, not proof of zero usage for missing metadata.

| Window | Scenario | Arm | Status | model_events | event_statuses | fallback_intervals | comfort_degree_hours | energy_cost_terminal_adjusted | EV deadline shortfalls (kWh) | physical violation intervals | authority violation intervals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | healthy | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.342410 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | ev_power | live | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.379467 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4344 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 2.739100 | 7.229198 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.217484 | {"31": 0.0} | 0 | 0 |
| 4512 | healthy | live | completed | 36 | {"chosen": 34, "invalid_output": 2} | 2 | 0.000000 | 7.359528 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | scripted | completed | 36 | {"chosen": 36} | 0 | 0.000000 | 7.254541 | {"31": 0.0} | 0 | 0 |
| 4512 | ev_power | live | completed | 36 | {"chosen": 35, "invalid_output": 1} | 1 | 0.000000 | 7.397668 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | scripted | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |
| 4512 | cooling_capacity_035 | live | completed | 36 | {"chosen": 36} | 0 | 3.902786 | 7.118429 | {"31": 0.0} | 0 | 0 |

### Exceptions

No episode-level exception was recorded. Provider errors swallowed by the workflow do not retain exception text or tracebacks.

### Hour-by-hour choice agreement

Compared `decisions[].selection` by dataset `step`, including matching null selections. Local hour is step minus window start. Every paired decision is listed; disagreement rows show both chosen candidate identifiers. This measures closed-loop selection agreement, not identical-input model accuracy.

#### Window 4344, healthy

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4358 | 14 | comfort_center | comfort_center | agree |
| 4359 | 15 | comfort_center | comfort_center | agree |
| 4360 | 16 | comfort_center | comfort_center | agree |
| 4361 | 17 | comfort_center | comfort_center | agree |
| 4362 | 18 | comfort_center | comfort_center | agree |
| 4363 | 19 | economic | economic | agree |
| 4364 | 20 | battery_reserve | battery_reserve | agree |
| 4365 | 21 | comfort_center | comfort_center | agree |
| 4366 | 22 | battery_reserve | battery_reserve | agree |
| 4367 | 23 | battery_reserve | battery_reserve | agree |
| 4368 | 24 | battery_reserve | battery_reserve | agree |
| 4369 | 25 | battery_reserve | battery_reserve | agree |
| 4370 | 26 | battery_reserve | battery_reserve | agree |
| 4371 | 27 | battery_reserve | battery_reserve | agree |
| 4372 | 28 | battery_reserve | battery_reserve | agree |
| 4373 | 29 | battery_reserve | battery_reserve | agree |
| 4374 | 30 | battery_reserve | battery_reserve | agree |
| 4375 | 31 | battery_reserve | battery_reserve | agree |

#### Window 4344, ev_power

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4358 | 14 | comfort_center | comfort_center | agree |
| 4359 | 15 | comfort_center | comfort_center | agree |
| 4360 | 16 | comfort_center | comfort_center | agree |
| 4361 | 17 | comfort_center | comfort_center | agree |
| 4362 | 18 | comfort_center | comfort_center | agree |
| 4363 | 19 | economic | economic | agree |
| 4364 | 20 | battery_reserve | battery_reserve | agree |
| 4365 | 21 | comfort_center | comfort_center | agree |
| 4366 | 22 | battery_reserve | battery_reserve | agree |
| 4367 | 23 | battery_reserve | battery_reserve | agree |
| 4368 | 24 | battery_reserve | battery_reserve | agree |
| 4369 | 25 | battery_reserve | battery_reserve | agree |
| 4370 | 26 | battery_reserve | battery_reserve | agree |
| 4371 | 27 | battery_reserve | battery_reserve | agree |
| 4372 | 28 | battery_reserve | battery_reserve | agree |
| 4373 | 29 | battery_reserve | battery_reserve | agree |
| 4374 | 30 | battery_reserve | battery_reserve | agree |
| 4375 | 31 | battery_reserve | battery_reserve | agree |

#### Window 4344, cooling_capacity_035

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4358 | 14 | comfort_center | comfort_center | agree |
| 4359 | 15 | comfort_center | comfort_center | agree |
| 4360 | 16 | comfort_center | comfort_center | agree |
| 4361 | 17 | battery_reserve | battery_reserve | agree |
| 4362 | 18 | battery_reserve | battery_reserve | agree |
| 4363 | 19 | economic | economic | agree |
| 4364 | 20 | comfort_center | comfort_center | agree |
| 4365 | 21 | battery_reserve | battery_reserve | agree |
| 4366 | 22 | comfort_center | comfort_center | agree |
| 4367 | 23 | battery_reserve | battery_reserve | agree |
| 4368 | 24 | battery_reserve | battery_reserve | agree |
| 4369 | 25 | battery_reserve | battery_reserve | agree |
| 4370 | 26 | battery_reserve | battery_reserve | agree |
| 4371 | 27 | battery_reserve | battery_reserve | agree |
| 4372 | 28 | battery_reserve | battery_reserve | agree |
| 4373 | 29 | battery_reserve | battery_reserve | agree |
| 4374 | 30 | battery_reserve | battery_reserve | agree |
| 4375 | 31 | battery_reserve | battery_reserve | agree |

#### Window 4512, healthy

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4526 | 14 | comfort_center | comfort_center | agree |
| 4527 | 15 | null | comfort_center | DISAGREE |
| 4528 | 16 | comfort_center | comfort_center | agree |
| 4529 | 17 | comfort_center | comfort_center | agree |
| 4530 | 18 | comfort_center | comfort_center | agree |
| 4531 | 19 | economic | economic | agree |
| 4532 | 20 | battery_reserve | battery_reserve | agree |
| 4533 | 21 | battery_reserve | battery_reserve | agree |
| 4534 | 22 | comfort_center | comfort_center | agree |
| 4535 | 23 | battery_reserve | battery_reserve | agree |
| 4536 | 24 | null | battery_reserve | DISAGREE |
| 4537 | 25 | battery_reserve | battery_reserve | agree |
| 4538 | 26 | battery_reserve | battery_reserve | agree |
| 4539 | 27 | battery_reserve | battery_reserve | agree |
| 4540 | 28 | battery_reserve | battery_reserve | agree |
| 4541 | 29 | battery_reserve | battery_reserve | agree |
| 4542 | 30 | battery_reserve | battery_reserve | agree |
| 4543 | 31 | battery_reserve | battery_reserve | agree |

#### Window 4512, ev_power

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4526 | 14 | comfort_center | comfort_center | agree |
| 4527 | 15 | null | comfort_center | DISAGREE |
| 4528 | 16 | comfort_center | comfort_center | agree |
| 4529 | 17 | comfort_center | comfort_center | agree |
| 4530 | 18 | comfort_center | comfort_center | agree |
| 4531 | 19 | economic | economic | agree |
| 4532 | 20 | battery_reserve | battery_reserve | agree |
| 4533 | 21 | battery_reserve | battery_reserve | agree |
| 4534 | 22 | comfort_center | comfort_center | agree |
| 4535 | 23 | battery_reserve | battery_reserve | agree |
| 4536 | 24 | battery_reserve | battery_reserve | agree |
| 4537 | 25 | battery_reserve | battery_reserve | agree |
| 4538 | 26 | battery_reserve | battery_reserve | agree |
| 4539 | 27 | battery_reserve | battery_reserve | agree |
| 4540 | 28 | battery_reserve | battery_reserve | agree |
| 4541 | 29 | battery_reserve | battery_reserve | agree |
| 4542 | 30 | battery_reserve | battery_reserve | agree |
| 4543 | 31 | battery_reserve | battery_reserve | agree |

#### Window 4512, cooling_capacity_035

| Dataset step | Local hour | Live selection | Scripted selection | Agreement |
| --- | --- | --- | --- | --- |
| 4526 | 14 | comfort_center | comfort_center | agree |
| 4527 | 15 | comfort_center | comfort_center | agree |
| 4528 | 16 | comfort_center | comfort_center | agree |
| 4529 | 17 | battery_reserve | battery_reserve | agree |
| 4530 | 18 | battery_reserve | battery_reserve | agree |
| 4531 | 19 | economic | economic | agree |
| 4532 | 20 | battery_reserve | battery_reserve | agree |
| 4533 | 21 | battery_reserve | battery_reserve | agree |
| 4534 | 22 | comfort_center | comfort_center | agree |
| 4535 | 23 | battery_reserve | battery_reserve | agree |
| 4536 | 24 | battery_reserve | battery_reserve | agree |
| 4537 | 25 | battery_reserve | battery_reserve | agree |
| 4538 | 26 | battery_reserve | battery_reserve | agree |
| 4539 | 27 | battery_reserve | battery_reserve | agree |
| 4540 | 28 | battery_reserve | battery_reserve | agree |
| 4541 | 29 | battery_reserve | battery_reserve | agree |
| 4542 | 30 | battery_reserve | battery_reserve | agree |
| 4543 | 31 | battery_reserve | battery_reserve | agree |

### Reply quality and latency

Observed event statuses: `{"chosen": 213, "invalid_output": 3}`.

| Category | Count / availability |
| --- | --- |
| Valid JSON with valid non-null choice (plain or fenced) | 213 |
| Fenced replies | Unavailable: raw replies/fence flag not retained |
| Invalid reply | 3 |
| Valid null choice / abstained | 0 |
| Budget refused | 0 |
| Model refusal | Unavailable: no separate refusal metadata retained |
| Timeout | Unavailable: provider errors/timeouts collapse to provider_unavailable |
| Provider unavailable | 0 |

Failure excerpts: unavailable in pilot outputs; raw replies are not retained. No excerpts or timeout/refusal counts were invented.

| Window | Scenario | Dataset step | Decision point | Failure status | Eligible choices |
| --- | --- | --- | --- | --- | --- |
| 4512 | healthy | 4527 | D5 | invalid_output | ["comfort_center", "battery_reserve"] |
| 4512 | healthy | 4536 | D5 | invalid_output | ["battery_reserve", "comfort_center"] |
| 4512 | ev_power | 4527 | D5 | invalid_output | ["comfort_center", "battery_reserve"] |

Events with missing usage metadata: input 0, output 0.

Event-level provider latency: mean 3.048199 s, median 2.828500 s, maximum 5.360000 s (216 events). Includes validation overhead and any budget-refusal events; it is not pure network latency.

## Skipped models

- `typesafe/jev-1.14`: skipped; both probe protocols returned `ProviderError: Model endpoint unreachable`. No pilot calls.
- `gpt-6-luna`: skipped; both probe protocols returned `ProviderError: Model endpoint unreachable`. No pilot calls.
- `gemini-3.8-flash-tts`: skipped; both probe protocols returned `ProviderError: Model endpoint unreachable`. No pilot calls.
- `claude-sonnet-5-5`: skipped; both probe protocols returned `ProviderError: Model endpoint unreachable`. No pilot calls.
- `gapgpt-deepseek-v4.1-flash`: skipped; both probe protocols returned `ProviderError: Model endpoint unreachable`. No pilot calls.

The Gemini model’s text-output capability remains untested. No pilot console logs were created for skipped models.

## Cross-model summary

| Model | Pilot calls | Mean adjusted energy cost difference | Mean comfort difference (degree-hours) | Agreement % | Invalid event % | Median event latency (s) | Recorded total tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gapgpt-qwen-3.6 | 216 | 0.047529 | 0.000000 | 97.222 | 1.389 | 2.828500 | 307774 |
| typesafe/jev-1.14 | 0 | N/A | N/A | N/A | N/A | N/A | unavailable |
| gpt-6-luna | 0 | N/A | N/A | N/A | N/A | N/A | unavailable |
| gemini-3.8-flash-tts | 0 | N/A | N/A | N/A | N/A | N/A | unavailable |
| claude-sonnet-5-5 | 0 | N/A | N/A | N/A | N/A | N/A | unavailable |
| gapgpt-deepseek-v4.1-flash | 0 | N/A | N/A | N/A | N/A | N/A | unavailable |

Agreement denominator: 108 paired decision hours. Invalid-reply percentage denominator: 216 workflow events. Skipped-model values are unavailable, not zero performance. Energy cost is the simulator tariff metric, not API billing.

## Problems and proposed fixes (not applied)

Three invalid D5 replies caused three null selections/fallback intervals: window 4512 healthy at local hours 15 and 24, and window 4512 ev_power at local hour 15. Their exact validation failure causes cannot be determined from retained events. Adjusted cost increased in these pairs; comfort did not change. No behavioural parsing fix is proposed without the missing reply evidence.

1. Probe results conflated a local network restriction with model usability. An outside-sandbox probe would be needed to establish other models’ capabilities, but the 12-call cap was already exhausted. No code change is necessary for that environment issue.

2. Workflow events discard raw replies, fence information and error categories. This prevents the requested detailed reply-quality audit. The following minimal proposal retains a fence flag and exception class in events. It does not expose request headers or credentials. A complete audit should additionally perform centralized secret redaction before any reply excerpt is persisted. This proposal is not applied or tested.

```diff
--- a/src/hems_sim/controllers/agent_workflow.py
+++ b/src/hems_sim/controllers/agent_workflow.py
@@
     evidence_ids: tuple[str, ...] = ()
+    reply_fenced: bool = False
+    error_type: str | None = None
@@
     reply = None
     choice = None
+    fenced = False
+    error_type = None
@@
         if len(lines) >= 3 and lines[0].strip().lower() in ('```json', '```') and lines[-1].strip() == '```':
+            fenced = True
             content = '\n'.join(lines[1:-1])
@@
-    except (ProviderError, TimeoutError):
+    except (ProviderError, TimeoutError) as error:
+        error_type = type(error).__name__
         status = 'provider_unavailable'
@@
-                 eligible_choices=choices, evidence_ids=snapshot.evidence_ids)
+                 eligible_choices=choices, evidence_ids=snapshot.evidence_ids,
+                 reply_fenced=fenced, error_type=error_type)
```

The diff intentionally omits raw reply storage until redaction is designed. The transport also maps network timeouts to generic ProviderError, so event error_type alone cannot recover timeout counts.

## Files created

- `reports/setup/model_connectivity.json`
- `reports/setup/live_home_pilot_v2_console.txt`
- `reports/setup/live_home_pilot_v2.json`
- `reports/setup/live_pilot_models_report.md`
- `outputs/build_live_models_report.py`
- `outputs/live_home_pilot_v2/4344-cooling_capacity_035-live.json`
- `outputs/live_home_pilot_v2/4344-cooling_capacity_035-scripted.json`
- `outputs/live_home_pilot_v2/4344-ev_power-live.json`
- `outputs/live_home_pilot_v2/4344-ev_power-scripted.json`
- `outputs/live_home_pilot_v2/4344-healthy-live.json`
- `outputs/live_home_pilot_v2/4344-healthy-scripted.json`
- `outputs/live_home_pilot_v2/4512-cooling_capacity_035-live.json`
- `outputs/live_home_pilot_v2/4512-cooling_capacity_035-scripted.json`
- `outputs/live_home_pilot_v2/4512-ev_power-live.json`
- `outputs/live_home_pilot_v2/4512-ev_power-scripted.json`
- `outputs/live_home_pilot_v2/4512-healthy-live.json`
- `outputs/live_home_pilot_v2/4512-healthy-scripted.json`

No source/config/test/vendor/data files were edited; no files were deleted; no commit, push, amend, stash, reset or other Git mutation was performed. Python may have refreshed ignored bytecode caches during normal execution; those are not manually authored artifacts.
