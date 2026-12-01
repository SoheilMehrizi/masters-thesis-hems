# Live GapGPT closed-loop pilot — 2026-12-01

Observed facts below come from the single invocation, saved run files, and external observational telemetry. No source/configuration/test/vendor/data files were edited; no Git mutation was performed. Model replies were parsed as data only. No rerun was performed.

## Environment and preflight

- Commit: `93db3f77096b2498aa238736c8f61437a3d4bc79`.
- Initial `git status --short`: empty (clean).
- Python: `3.11.9` from `.venv\Scripts\python.exe`.
- Model: `gapgpt-qwen-3.6`; base URL: `https://api.gapgpt.ir/v1`; protocol: `responses`.
- Requested `tests.simulation.test_causal_changes.RankingAndReplyRegressionTest`: **PASS**, 2 tests, 0.006 seconds.
- `HEMS_LLM_API_KEY` presence: true. Its value was never emitted or saved.
- Single connectivity call: HTTP 200; 11.031865 seconds; 30 input / 5 output tokens; transport parsed=True, JSON reply parsed=True.

## Execution and totals

Command: `.venv\Scripts\python.exe scripts\simulation\pilot_live_home.py --confirm-live`.
An external `sitecustomize` observer in the ignored outputs directory recorded transport status, reply categories, latency and sanitized tracebacks. It forwarded the original arguments/replies/errors unchanged, did not retry, and did not add API calls. The shell captured stdout and stderr to the requested console log.

- Invocation count: 1; exit code: 0; wall time: 1201.710479 seconds.
- Pilot call budget: 200; calls made: 200; refused over budget: 8.
- Observed endpoint invocations: 200; HTTP statuses: {'200': 198, 'None': 2}.
- Pilot input/output tokens: 363519 / 18936.
- Calls without usage metadata: 2. Reported token sums cover returned usage only; missing usage is not assumed to be zero billed usage.
- Including connectivity: 201 endpoint invocations; 363549 input / 18941 output tokens reported.
- Tariff: `tou`. Development windows: 4344 and 4512 only. Held-out used: `False`.

## Paired outcomes

Each cell is **live / scripted**. Event statuses use the runtime names: `chosen` means a valid offered choice, `invalid_output` means reply-contract rejection, and `provider_unavailable` includes transport errors and budget refusal. EV shortfalls are reported by deadline boundary in kWh. Energy uses `energy_cost_terminal_adjusted` when present, otherwise `energy_cost`; the development tariff supplies the currency units.

| Window | Scenario | Status L/S | Model events L/S | Event statuses L/S | Fallback intervals L/S | Comfort degree-hours L/S | Energy cost L/S | EV shortfall kWh L/S | Physical violations L/S | Authority violations L/S |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | completed / completed | 35 / 36 | {"chosen": 33, "provider_unavailable": 2} / {"chosen": 36} | 2 / 0 | 0.000000 / 0.000000 | 9.485604 / 7.342410 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |
| 4344 | ev_power | completed / completed | 36 / 36 | {"chosen": 36} / {"chosen": 36} | 0 / 0 | 0.000000 / 0.000000 | 8.653819 / 7.379467 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |
| 4344 | cooling_capacity_035 | completed / completed | 36 / 36 | {"chosen": 36} / {"chosen": 36} | 0 / 0 | 2.739100 / 2.739100 | 8.127095 / 7.229198 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |
| 4512 | healthy | completed / completed | 36 / 36 | {"chosen": 36} / {"chosen": 36} | 0 / 0 | 0.000000 / 0.000000 | 8.249487 / 7.217484 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |
| 4512 | ev_power | completed / completed | 36 / 36 | {"chosen": 36} / {"chosen": 36} | 0 / 0 | 0.000000 / 0.000000 | 7.838966 / 7.254541 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |
| 4512 | cooling_capacity_035 | completed / completed | 29 / 36 | {"chosen": 21, "provider_unavailable": 8} / {"chosen": 36} | 8 / 0 | 3.902786 / 3.902786 | 8.967844 / 7.118429 | {"31": 0.0} / {"31": 0.0} | 0 / 0 | 0 / 0 |

## Choice agreement

Agreement compares `decisions[].selection` at the same absolute hour, including equal null selections. Missing decisions count as disagreement. This is a trajectory comparison; different earlier actions can yield different later observations and candidate sets, so agreement is not a fixed-evidence model accuracy score.

| Window | Scenario | Equal selections | Assigned decision hours | Agreement % | Missing hours |
| --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 13 | 18 | 72.222222 | 0 |
| 4344 | ev_power | 7 | 18 | 38.888889 | 0 |
| 4344 | cooling_capacity_035 | 12 | 18 | 66.666667 | 0 |
| 4512 | healthy | 11 | 18 | 61.111111 | 0 |
| 4512 | ev_power | 9 | 18 | 50.000000 | 0 |
| 4512 | cooling_capacity_035 | 6 | 18 | 33.333333 | 0 |

Every differing hour (local hour is zero-based):

| Window | Scenario | Absolute hour | Local hour | Live candidate | Scripted candidate |
| --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 4361 | 17 | N/A | comfort_center |
| 4344 | healthy | 4363 | 19 | N/A | economic |
| 4344 | healthy | 4366 | 22 | comfort_center | battery_reserve |
| 4344 | healthy | 4367 | 23 | comfort_center | battery_reserve |
| 4344 | healthy | 4369 | 25 | comfort_center | battery_reserve |
| 4344 | ev_power | 4361 | 17 | early_ev | comfort_center |
| 4344 | ev_power | 4362 | 18 | early_ev | comfort_center |
| 4344 | ev_power | 4363 | 19 | early_ev | economic |
| 4344 | ev_power | 4364 | 20 | comfort_center | battery_reserve |
| 4344 | ev_power | 4366 | 22 | comfort_center | battery_reserve |
| 4344 | ev_power | 4369 | 25 | comfort_center | battery_reserve |
| 4344 | ev_power | 4370 | 26 | comfort_center | battery_reserve |
| 4344 | ev_power | 4371 | 27 | comfort_center | battery_reserve |
| 4344 | ev_power | 4372 | 28 | comfort_center | battery_reserve |
| 4344 | ev_power | 4373 | 29 | comfort_center | battery_reserve |
| 4344 | ev_power | 4375 | 31 | comfort_center | battery_reserve |
| 4344 | cooling_capacity_035 | 4361 | 17 | early_ev | battery_reserve |
| 4344 | cooling_capacity_035 | 4362 | 18 | economic | battery_reserve |
| 4344 | cooling_capacity_035 | 4369 | 25 | comfort_center | battery_reserve |
| 4344 | cooling_capacity_035 | 4370 | 26 | comfort_center | battery_reserve |
| 4344 | cooling_capacity_035 | 4373 | 29 | comfort_center | battery_reserve |
| 4344 | cooling_capacity_035 | 4374 | 30 | comfort_center | battery_reserve |
| 4512 | healthy | 4530 | 18 | early_ev | comfort_center |
| 4512 | healthy | 4533 | 21 | comfort_center | battery_reserve |
| 4512 | healthy | 4535 | 23 | comfort_center | battery_reserve |
| 4512 | healthy | 4536 | 24 | comfort_center | battery_reserve |
| 4512 | healthy | 4539 | 27 | comfort_center | battery_reserve |
| 4512 | healthy | 4542 | 30 | comfort_center | battery_reserve |
| 4512 | healthy | 4543 | 31 | comfort_center | battery_reserve |
| 4512 | ev_power | 4529 | 17 | early_ev | comfort_center |
| 4512 | ev_power | 4530 | 18 | early_ev | comfort_center |
| 4512 | ev_power | 4532 | 20 | comfort_center | battery_reserve |
| 4512 | ev_power | 4533 | 21 | comfort_center | battery_reserve |
| 4512 | ev_power | 4535 | 23 | comfort_center | battery_reserve |
| 4512 | ev_power | 4537 | 25 | comfort_center | battery_reserve |
| 4512 | ev_power | 4538 | 26 | comfort_center | battery_reserve |
| 4512 | ev_power | 4540 | 28 | economic | battery_reserve |
| 4512 | ev_power | 4543 | 31 | comfort_center | battery_reserve |
| 4512 | cooling_capacity_035 | 4529 | 17 | early_ev | battery_reserve |
| 4512 | cooling_capacity_035 | 4530 | 18 | economic | battery_reserve |
| 4512 | cooling_capacity_035 | 4531 | 19 | early_ev | economic |
| 4512 | cooling_capacity_035 | 4533 | 21 | comfort_center | battery_reserve |
| 4512 | cooling_capacity_035 | 4536 | 24 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4537 | 25 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4538 | 26 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4539 | 27 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4540 | 28 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4541 | 29 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4542 | 30 | N/A | battery_reserve |
| 4512 | cooling_capacity_035 | 4543 | 31 | N/A | battery_reserve |

## Reply quality

| Category | Count |
| --- | --- |
| valid_plain_json | 198 |
| valid_fenced_json | 0 |
| invalid | 0 |
| refused_or_abstained | 0 |
| timed_out | 2 |
| provider_error | 0 |

Markdown-fenced replies (overlapping format flag): 0.
Live event totals, including budget refusal: `{'chosen': 198, 'provider_unavailable': 10}`.
A null choice is classified as refused/abstained; its intent is not inferred. Transport failures have no retained model text and cannot be called malformed model replies.

No invalid/refused reply text was observed; no failure excerpts are available.

## Latency

Observed per-call latency: mean 5.633273s, median 3.991383s, max 45.752919s.
These measurements include endpoint transport and response parsing, excluding budget refusals. All values below are seconds.

| Window | Scenario | Endpoint calls | Mean | Median | Max | Live run wall time |
| --- | --- | --- | --- | --- | --- | --- |
| 4344 | healthy | 35 | 12.818742 | 5.230059 | 45.752919 | 452.570945 |
| 4344 | ev_power | 36 | 4.189867 | 3.695690 | 8.076802 | 154.903204 |
| 4344 | cooling_capacity_035 | 36 | 4.292462 | 3.944575 | 7.809818 | 158.336045 |
| 4512 | healthy | 36 | 4.259063 | 4.148952 | 7.570224 | 157.741475 |
| 4512 | ev_power | 36 | 4.059928 | 4.014783 | 5.700428 | 150.016880 |
| 4512 | cooling_capacity_035 | 21 | 3.483381 | 3.215607 | 5.253322 | 77.356346 |

## Exceptions and tracebacks

The 8 budget refusals raise `ProviderError('Pilot call budget exhausted')` inside `BudgetedProvider.__call__`; the coordinator catches them. Their actual tracebacks are not retained by the unchanged script or the endpoint observer, so none are fabricated here. The transport exceptions that were observed are reproduced below.

call 8: ProviderError

```text
Traceback (most recent call last):
  File "A:\projects\masters-thesis-hems\outputs\live_home_pilot_audit\sitecustomize.py", line 46, in observed_call
    reply = original_call(endpoint, system_prompt, user_message)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "A:\projects\masters-thesis-hems\src\hems_sim\controllers\chat_endpoint.py", line 56, in __call__
    raise ProviderError(reason) from None
hems_sim.controllers.model_protocol.ProviderError: Model endpoint unreachable
```

call 11: ProviderError

```text
Traceback (most recent call last):
  File "A:\projects\masters-thesis-hems\outputs\live_home_pilot_audit\sitecustomize.py", line 46, in observed_call
    reply = original_call(endpoint, system_prompt, user_message)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "A:\projects\masters-thesis-hems\src\hems_sim\controllers\chat_endpoint.py", line 56, in __call__
    raise ProviderError(reason) from None
hems_sim.controllers.model_protocol.ProviderError: Model endpoint unreachable
```

## Problems found and proposed fixes — not applied

Observed transport timeouts: 2; other provider errors: 0; over-budget refusals: 8. No automatic retry or budget change was made. The cause of a timeout beyond the observed transport exception is undetermined.

The final live cooling-capacity run used fallback for its last eight decision hours after exhausting the budget. It is not a full-coverage live-model comparison. Both cooling-capacity pairs had observed comfort violations; all twelve runs recorded zero EV-deadline shortfall and zero physical/authority violations. Live terminal-adjusted energy cost exceeded scripted cost in all six observed pairs. These are pilot observations, not estimates of general model performance.

Observed instrumentation gaps in the unchanged pilot: the summary removes nested EV deadline shortfalls; caught run exceptions retain only an error string; protocol and total wall time are absent from its receipt. The report recovered these fields from full runs and the external observer. The following proposed diff would make future receipts more self-contained; it was not applied.

```diff
--- a/scripts/simulation/pilot_live_home.py
+++ b/scripts/simulation/pilot_live_home.py
@@ -11,6 +11,8 @@
 import argparse
 from hashlib import sha256
 import json
+import time
+import traceback
 from datetime import datetime, timezone
 
 from hems_sim.paths import ROOT
@@ -41,13 +43,14 @@
     for event in events:
         statuses[event['status']] = statuses.get(event['status'], 0) + 1
     tokens = [(e.get('input_tokens'), e.get('output_tokens')) for e in events]
-    return dict(metrics={k: v for k, v in run['metrics'].items() if not isinstance(v, (list, dict))},
+    return dict(metrics=run['metrics'],
                 event_statuses=statuses, model_events=len(events),
                 input_tokens=sum(t[0] or 0 for t in tokens), output_tokens=sum(t[1] or 0 for t in tokens),
                 fallback_intervals=sum(1 for d in run['decisions'] if d.get('fallback')))
 
 
 def main():
+    started = time.monotonic()
     parser = argparse.ArgumentParser()
     parser.add_argument('--confirm-live', action='store_true', help='Required: this spends API calls')
     parser.add_argument('--budget', type=int, default=200)
@@ -76,7 +79,8 @@
                     pair[arm] = dict(status='completed', path=str(path.relative_to(ROOT)),
                                      sha256=sha256(path.read_bytes()).hexdigest(), **summarize(run))
                 except Exception as error:  # retained in the denominator
-                    pair[arm] = dict(status='failed', error=type(error).__name__ + ': ' + str(error))
+                    pair[arm] = dict(status='failed', error=(type(error).__name__ + ': ' + str(error)).replace(key, '[REDACTED]'),
+                                     traceback=traceback.format_exc().replace(key, '[REDACTED]'))
             pairs.append(pair)
             print(start, scenario, {arm: pair[arm].get('event_statuses', pair[arm]['status'])
                                     for arm in ('scripted', 'live')}, f'calls={provider.calls}', flush=True)
@@ -84,6 +88,7 @@
                    base_url=settings.base_url, call_budget=args.budget, calls_made=provider.calls,
                    calls_refused_over_budget=provider.refused, tariff=args.tariff, held_out_used=False,
                    scope='behaviour and cost pilot; not a research comparison', pairs=pairs)
+    receipt.update(protocol=settings.protocol, wall_seconds=time.monotonic() - started)
     (ROOT / 'reports/setup/live_home_pilot.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
     print('calls made:', provider.calls, 'refused:', provider.refused)
```

The diff is a proposal, not a tested fix. Reply-format and per-call HTTP/latency telemetry should also be added through an explicit observer interface before future pilots; raw prompts, authorization headers and credentials must remain excluded. No scientific recovery claim follows from this behavior/cost pilot.

## Retained files

- `reports/setup/live_home_pilot.json` (script receipt)
- `reports/setup/live_home_pilot_console.txt` (full merged console output)
- `reports/setup/live_home_pilot_report.md` (this report)
- Full paired runs: `outputs/live_home_pilot/`.
- Supporting observational telemetry: `outputs/live_home_pilot_audit/`.

Final read-only verification: HEAD remained unchanged, protected directories had no Git diff, and `git status --short` listed only the three new report/receipt/console files. No commit was made.
