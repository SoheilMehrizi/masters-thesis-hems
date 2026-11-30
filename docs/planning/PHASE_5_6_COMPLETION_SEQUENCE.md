# Sequential phase 5–6 acceptance extension

Requested by the researcher on 2026-11-29. Earlier P5/P6 checkmarks retain their
documented fixture scope. This register tracks the remaining broader gates;
a later gate must not start implementation until the current gate has passed
its checks or the researcher explicitly changes the sequence.

The 2026-11-27 approval in
`configs/simulation/notebook_study_candidate_v1.json` already permits four
physical windows per split and bounded simulation-only probes. Do not ask
for that authorization again. Final protocol approval remains separate and
the test split stays disabled.

| Order | Gate | Closure evidence | Status |
| --- | --- | --- | --- |
| 1 | P5 response likelihoods and unknown/abstention calibration beyond the EV fixture | Fit-only parameters, independent physical calibration support, all assigned failures retained, grouped risk/coverage and proper scores; a subsequent untouched development check with no refit. Explicitly enumerate supported mechanisms and unsupported contexts. | Fixed-action response-block validation passed: 216 assignments. General online activation remains open; do not infer it from this result. |
| 2 | P5 public identifiability and matched baselines | Public-meter battery equipment/model factorial; common-evidence rule/Bayesian comparisons; distinguish observable cause sets from unexcited/confounded mechanisms and mediated cascade symptoms. | 32 matched battery factorial cases passed. Rule/Bayesian baseline errors retained: 64/72 calibration and 70/72 development correct. Cascade without headroom evidence remains confounded. |
| 3 | P5 selective tests and interventional uncertainty | Paired isolated one-interval tests within the approved numerical probe policy, supported likelihoods, value/burden calculation, and multi-step prediction support/uncertainty limits. | 12 matched device/window cases and three no-dispatch rejection cases passed. Unit-preserving lexicographic test value implemented. Multi-step support is receding validation, not an open-loop thermal guarantee. |
| 4 | P6 Twin-supported conditional multi-device execution | Independent safety/authority validation at each step, fresh replan bindings, expiry, immutable delivery records, restart/reconciliation, observed outcome verification, all-device thermal/EV/storage witnesses and failed paths. | Ten simulator cases passed, including nominal deadline checks, lost acknowledgement and revoked authority. Shared executor integrated into the whole-home runner; 47/47 development assignments completed with zero recorded physical/authority violations. |
| 5 | P6 baselines/probes and M5 reconciliation | Common admitted candidate sets, valid passive/single-action contrasts, bounded probes and end-to-end integration receipts; reconcile completed/remaining registers. | Still open: online calibrated diagnosis and automatic probe selection are not connected; the whole-home runner still rejects passive-only/single-action variants rather than exposing ineffective aliases. |
| 6 | P8 first implementation task | Start only after gates 1–5. Resolve protocol/scorer/statistical dependencies explicitly; no final execution before the approved freeze. | Not started. |

## Gate 1 work

- Fixed the whole-home diagnosis evidence boundary: all modes reject interval
  reuse, incomplete hypothesis sets, invalid cutoffs and unsupported predictions.
- Added `home_calibration.py` with fit-only response scales, physical-group
  accounting, calibration-only threshold selection and explicit rejection.
- Added `validate_home_calibration.py` to collect fixed-action simulator
  responses from the approved fit/calibration windows. The test split is never
  executed. This is offline model validation, not a deployed active probe.
- The first 144-episode pilot is retained in
  `reports/setup/home_response_calibration_pilot_v1.json`. No execution failed,
  but saturated discharge intervals were unsupported, eliminating the cooling
  and discharge response evidence. The gate rejected the candidate despite zero
  errors among the accepted subset. No model or policy was activated.
- A reduced discharge command retained the informative samples. The revised
  fit/calibration/development collection completed 216 assignments. Calibration
  and development each accepted 72/72 correctly at the selected 0.75 threshold.
  The inactive candidate is `configs/simulation/home_response_calibration_v1.json`.
  Its explicit unsupported contexts include general online trajectories. It
  must not replace the provisional online diagnosis simply because these fixed
  identification sequences passed.

## Current completion boundary — 2026-11-30

The [execution follow-up](../../reports/setup/phase5_6_execution_followup.md)
records the integrated executor and fresh checks. P5/P6 and M5 are **not yet
fully closed**. The next work is to validate and connect online diagnostic
support and value-selected probes, then exercise meaningful passive-only and
single-action whole-home variants. P8 has not started; retaining that boundary
honors the requested completion order. Existing experimental method failures
and unknown recoverability labels are not implementation successes or recovery
claims.
