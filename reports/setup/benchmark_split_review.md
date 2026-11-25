# P2.14 approved development split allocation

Approved and frozen by the researcher on 2026-11-23. The roster contains 16
assignments across four physical groups. Each group keeps both seeds (2022
and 2023) and both paraphrase slots together. Slots reserve wording variants
within their group. They do not certify new English requests beyond the
approved P2.12 slate.

| Split | Episode start | Accessible rows, inclusive | Request family |
| --- | ---: | --- | --- |
| Fit | 240 | 216–318 | Constraint first |
| Calibration | 2568 | 2544–2646 | Deadline first |
| Development | 4344 | 4320–4422 | Confirmed update |
| Test | 6744 | 6720–6822 | Routine then exception |

The access envelopes include 24 rows of history, the 72 controlled rows and
the terminal row, and a six-row forecast margin. The split gate rejects
cross-split and out-of-window row requests. Within an assigned window, the
controller still uses the independent decision-time cutoff for history and
issued forecasts. The roster records split and scenario assignments. It does
not expose evaluator-only event truth to the controller.

The test group reserves heating-capacity derating to 70% combined with a 20%
PV overforecast. That combination of levels differs from the development
fixture (50% capacity and 30% PV overforecast). This is the reserved development generalization case. The held-out plant, requests and outcomes were not run or
scored in this audit. Eligibility must be checked independently of controller
outcomes before the test cohort is used.

The audit validated all 16 assignments and rejected 55 invalid requests or
allocation variants. These included past and future row breaches, wrong split
access, reuse of pilot-exposed rows, moving the reservation out of test,
shared request families, overlapping physical access envelopes, fractional
row requests and negative forecast row budgets. The approved draft hash is recorded in the manifest. The post-approval audit records the frozen hash and roster.

[Frozen development allocation](../../configs/simulation/benchmark_split_candidate_v1.json) ·
[Validation evidence](benchmark_split_validation.json)

Run `.venv/Scripts/python.exe scripts/simulation/validate_benchmark_splits.py`
to repeat the audit. Researcher approval covers these four windows and the reserved test recipe. This is the first development benchmark allocation,
with the final experiment size and coverage to follow the evaluation protocol.
