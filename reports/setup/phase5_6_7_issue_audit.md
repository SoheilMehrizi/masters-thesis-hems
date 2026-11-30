# Phase 5–7 issue audit — 2026-11-28

This audit preserves the existing uncommitted dashboard, whole-home, Twin and
notebook work. It repairs executable development contracts without promoting
fixture evidence into final research acceptance. No held-out campaign, live
provider campaign, model promotion, dependency installation or publication was
performed.

## Repairs

| Phase | Defect and correction | Regression evidence |
| --- | --- | --- |
| P5 | Diagnostic threshold selection accepted inconsistent correctness flags, non-boolean correctness values and unsupported disposition labels. Reject these before computing grouped risk/coverage. | `test_threshold_selection_requires_unknown_group_support` |
| P6 | A verified first step could lead to a second dispatch using a cutoff before that first outcome was available. Persist dispatch cutoff and require the next action's cutoff to be at least the previous settled boundary. | `test_structural_and_dispatch_gates` checks no premature second send and successful later resumption. |
| P6 | Existing SQLite dispatch logs need a non-destructive migration for the timing check. Add a nullable cutoff transactionally; preserve old claims and require reconciliation before advancing a legacy claim with unknown timing. | `test_legacy_dispatch_database_is_preserved` |
| P7 | The replacement adapter did not contain the shared ProviderError used by model transports. Cascade now defers to its LLM, Replace abstains, and unavailable LLM calls return no executable selection. Validate gate confidence types and model/version strings. | `test_provider_failure_is_contained` across D1/D2/D5 |
| P7 | The gate freezer checked row eligibility but did not independently audit roster overlap or reused trace/label provenance across fit and calibration. Add both checks, strict support/window parameters and per-case acceptance diagnostics. | `test_jev_calibration.py`: fit-only selection, independent rejection, physical/provenance isolation, invalid support and held-out rejection. |

## Fresh validation

- Full repository suite: **32 tests passed** in 25.209 seconds using
  `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` with loopback
  access. The initial restricted run hit WinError 10013 in the HTTP preview
  test and stalled in Streamlit; it was interrupted. The successful rerun
  includes preview routes, Streamlit, exports and legacy database migration.
- Causal decision simulator validation: PASS; selected floor 0.59, Brier 0.0800,
  four summer effect checks. This reproduces the bounded fixture result.
- Coordination runtime validation: PASS; three verified topologies and ten
  contained failures. The regenerated receipt contains fresh run IDs and timing.
- Jev freezer: three synthetic regression tests pass. No real Jev gate was frozen.
- Scoped whitespace check passes. The repository-wide check still reports
  pre-existing whitespace in the uncommitted dashboard/Compose changes;
  those unrelated edits were preserved.

## Acceptance still open

**P7.9:** a versioned Jev scorer, eligible independent decision labels and approved
support/error criteria remain necessary. Identifier checks detect declared
reuse; they do not establish the independence or quality of supplied annotations.

**P7.19:** the current dashboard reports EV fixture counts. Full matched cohorts,
backend outcome metrics and paired intervals are still required. Do not derive
scientific confidence intervals from repeated development fixture submissions.

**P7.20:** the approved Jev endpoint/exact model and its frozen D1/D2/D5 gate
versions are still missing. Existing GapGPT connectivity is not Jev validation.

P5/P6 remain complete only at the previously accepted development scope. The
full unfinished-task list, including remaining integration/calibration gates,
all 26 open tasks and four open milestones, is maintained in
[REMAINING_TASKS.md](../../agent/REMAINING_TASKS.md).
