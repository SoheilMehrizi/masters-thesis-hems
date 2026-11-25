# P2.15 package validation

Completed 2026-11-23. The local development package contains the simulator
fixture generator and replay runner, data card, source and rights audit,
frozen development manifests, outcome scorer and matched baseline evidence.
Its internal manifest verifies 71 files, including setup, recovered input and
model provenance records. Building twice from the same
snapshot produced identical ZIP bytes. The controller example is a separate
episode record and carries no evaluator labels or outcome traces.

The full development replay exited successfully. The nominal and disturbed
cohort witnesses were replayed again, producing the same timestamp-free
outcome digest. A second full run from the extracted archive used the pinned
local CityLearn environment and a separate copy of the recovered inputs.
All 16 regenerated evidence reports matched after ignoring recording
timestamps, and the rebuilt controller example was byte-identical. The
scorer passed two distinct executed action sequences and
matched the expected outcomes of both no-correction controls. Seven negative
checks rejected a missed EV deadline, an incomplete outcome window, an
unauthorized action, a failed safety check, a changed original contract,
failed restoration and failed prevention.

The archive requires the project's prepared simulator environment. It omits
vendor files, recovered data, weights and third-party datasets. Keep the
evaluator archive local. Public redistribution rights for simulator-derived
traces and final dataset claims remain subject to release and evaluation gates.
No held-out simulation ran during this validation.

[Package instructions](../../docs/research/BENCHMARK_PACKAGE_README.md) ·
[Package receipt](benchmark_package_validation.json) ·
[Scoring evidence](benchmark_scoring_validation.json)
