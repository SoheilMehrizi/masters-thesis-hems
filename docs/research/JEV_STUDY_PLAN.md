# Jev study plan (P7.9, H5) — researcher decisions 2026-12-06

Jev (`typesafe/jev-1.14`, GapGPT `/v1/systemone`) is an optional efficiency component (decision D002).
It can stand in for the workflow LLM at three decision points: D1 (route), D2 (diagnostic tool) and
D5 (intervention choice), in LLM-only, Replace and calibrated Cascade modes (METRICS_PROTOCOL, "Jev and
computational overhead"). The causal core and its confirmatory test (protocol_freeze_v1) are unaffected.

## Decisions (researcher, 2026-12-06)

| Item | Decision |
|---|---|
| Correct-choice labels | **Replay-based.** A choice is correct if its counterfactual replay on the plant (P8.14 finite-candidate replay, same state, same horizon) has zero lexicographic regret against the best offered choice, within the replay tool's tolerance. No manual labels. |
| Gate limits | **Accepted error ≤ 10 %, at least 30 accepted answers** per decision point, on fit traces, confirmed on calibration traces (`calibrate_jev_gates.py`). A point that cannot meet the limits gets no gate: Jev always defers to the LLM there. |
| Trace data | Fit and calibration windows of `stratified_split_v2`, reference house, development seeds. Cases: routine (no active fault), error recovery (fault with a supported diagnosis), ambiguous (abstain, unknown or confounded). |
| Final combination test | **New seeds (2024, 2025) on the 8 test windows.** Fresh episodes (new EV contracts and noise draws) on windows that were used once by the confirmatory test; disclosed as such. Requires a separate Jev freeze before it runs. |
| Non-inferiority margin | δ_R = 5 percentage points of verified recovery (approved 2026-12-03), plus lower mean inference cost. |

## Implementation (2026-12-06)

- `scripts/simulation/collect_jev_traces.py`: live Jev on full-workflow episodes (D1, D2, D5), fit and
  calibration windows x 6 scenarios (healthy, heating, cooling, EV power, battery discharge, cooling+battery),
  seed 2022, plain configuration so every choice replays exactly. Resumable; stops on an exhausted quota.
- `scripts/simulation/label_jev_traces.py`: replays the recorded fallback and every offered candidate at
  each consulted hour (H = 3 h); route labels (D1, D2) follow the workflow's own routing and assume a
  correct D5 choice downstream. The runtime now records each hour's fallback action (record only).
- `scripts/simulation/calibrate_jev_gates_v2.py`: the v1 acceptance rule on stratified_split_v2; a point
  that fails gets no gate instead of aborting.

## Jev freeze (researcher decision 2026-12-06: "Freeze Jev at D1")

`configs/simulation/jev_freeze_v1.json` fixes the combination and the test before any held-out Jev run:

- **Combination:** Jev Replace at D1 (D1 has no gate), gpt-6-luna at D5; full workflow, hierarchical,
  decision points D1 + D5, clean condition, reference house. Comparator: the same LLM at D1 and D5.
  Chosen because both delegation modes kept recovery at 1.00 in development and Jev at D1 saved the
  most LLM tokens.
- **Episodes:** neutral fixed-time handover construction (unchanged `build_handover_cohort_v3.build`) on
  the 8 test windows x fresh seeds 2024/2025 x the 17 handover faults; a seeded (2024), scenario-stratified
  sample of 64 episodes. Recoverability from the evaluator-only oracle witness.
- **Test:** H5 is supported iff the 2.5 % quantile of the paired recovery difference (Jev at D1 minus
  LLM-only, window-cluster bootstrap with episodes nested, 10,000 resamples, seed 20261206) is above
  -5 points **and** mean LLM tokens per episode are lower with Jev. Failed runs count as not restored.
- **Unlock:** seeds 2024/2025 run only on the test windows and only while both `protocol_freeze_v1` and
  `jev_freeze_v1` are valid (`hems_sim.experiments.jev_freeze`); any change to a frozen file relocks them.
- **Commands:** `run_jev_heldout.py --stage prepare` (offline), `run_jev_heldout.py --stage live
  --confirm-live`, then `analyze_jev_heldout.py`.

## Order of work

1. Collect live Jev decision traces (with confidence and probabilities) on fit and calibration episodes.
2. Label every offered choice by replay.
3. Freeze the gates with `calibrate_jev_gates.py` (limits above).
4. Development comparison per point and mode (LLM-only vs Replace vs Cascade), then select one combination.
5. Freeze the combination, then run it once on the new-seed test episodes against the LLM-only workflow.
