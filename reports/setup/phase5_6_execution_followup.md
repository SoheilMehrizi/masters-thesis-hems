# Phase 5–6 execution follow-up — 2026-11-30

## Implemented and checked

The whole-home runner now sends every scored interval through the shared typed
executor. A request binds the episode/start, observed opening, original evidence,
confirmed contract, action, model hypothesis and issued forecast. Independent
admission is recomputed before delivery. The confirmed EV target is checked at
its actual deadline rather than trusting a caller-supplied minimum.

Conditional plans persist their complete contract binding. Reopening the SQLite
log preserves claims, acknowledgements and verification. A missing acknowledgement
requires reconciliation and never triggers an automatic repeat. A second stage
requires a subsequent observed boundary. A fresh plan cannot reuse a claimed
episode cutoff or submit a new command behind a later command. A definite rejection
permits replacement at the same cutoff, while uncertainty does not.

Physical/authority admission is shared by normal and best-effort paths. A
best-effort action retains its explicit reason and does not count as satisfaction
of the original service requirements. If a proposed action violates physical
admission, the runner checks hold independently; if even hold is unsupported, it
stops before dispatch. Observed comfort/deadline failures remain in the results.

## Evidence

- `staged_home_execution_validation.json`: eight nominal simulator cases across
  four approved development windows and both seeds, one lost-acknowledgement case
  and one revoked-authority case. Each executed case has 15 verified intervals,
  eight plan creations, no duplicate dispatch and a checked 80% EV departure
  target. The revoked case sends zero commands.
- `whole_home_development_validation.json`: 47/47 assignments completed after
  executor integration, with zero recorded physical/authority violations. Comfort
  and deadline failures are retained. Recoverability is still undetermined, so
  these records do not assert verified recovery success.
- `test_home_execution.py`: restart/idempotency, stale and duplicate cutoffs,
  definite rejection versus uncertain delivery, altered requests/contracts,
  missing deadline observations, fresh replanning and unsafe fallback rejection.
- `home_dispatch_metadata_validation.json`: all 32 exported dispatch payload
  identities, including 18 scored intervals, matched their immutable SQLite
  claims. The export retains the complete request/admission binding rather than
  only its request prefix. The four executor tests passed again after this fix.
- Full regression suite after the cutoff refinement: 43 tests passed in 24.916
  seconds. A subsequently added deadline/evidence-binding regression and the
  three other executor tests also passed (four targeted executor tests).

The simulator actor remains alive in the staged restart witness; the durable
dispatcher is reopened. This is not a claim of restoring an arbitrary crashed
CityLearn process from a full checkpoint. Every thermal prediction is checked
one interval at a time with fresh observations; no open-loop multi-step forecast
coverage is asserted.

## Remaining before phase 8

1. The frozen response-block candidate is calibrated for fixed identification
   action sequences. General online diagnosis still reports provisional support;
   it needs its own coverage/calibration check and a compatible runtime adapter.
2. The bounded probe tool and test-value function need an automatic selector
   connected to supported online evidence, with probe delay/burden retained.
3. Whole-home passive-only and single-action variants must exercise those actual
   workflow differences. They remain rejected today rather than silently mapping
   to an identical full controller.
4. Reconcile M5 only after those integrated paths pass. Then begin P8 in dependency
   order, with final protocol approval and held-out isolation retained.

No later phase was marked complete by these development checks.
