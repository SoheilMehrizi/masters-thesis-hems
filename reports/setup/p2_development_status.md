# P2 development status

Validated 2026-11-23. P2.1–P2.15 have development evidence. The researcher approved all six P2.12 interpretations on 2026-11-23.
P2 and M2 are complete for the local development benchmark. Final evaluation and release retain their separate gates.

| Task | Evidence | Remaining gate |
| --- | --- | --- |
| P2.4 | Two separate predictive rollouts perturb the LSTM output and the effective battery conversion efficiency. Matched prefix and actions hold. Healthy controls reproduce exactly after the variants. [Results](degradation_validation.json) | Operational Twin service, calibration and promotion belong to P4. The predictive rollouts are development candidates. |
| P2.5 | Seven variants cover six abrupt persistent mechanisms, with separate heating and cooling cases. Stored kWh stays continuous at battery-capacity onset using CityLearn's usable-capacity history. Native SOC keeps its nominal denominator and the ledger reports usable SOC separately. [Results](degradation_validation.json) | Numeric severity and duration are provisional. Gradual and temporary profiles require further validation. |
| P2.6 | Five 72-transition runs check accepted, delayed, missing, stale-preference and stale-plan deliveries. The independent fixture gate applies zero EV charge when it rejects or receives no command. A late command has the wrong interval and stays rejected. [Results](plan_delivery_validation.json) | Production authorization and other device fallback policies belong to later runtime phases. |
| P2.7 | All three simultaneous cases pass with isolated controls. A separate 6 kW settled-load fixture reproduced HVAC-to-EV mediation in one of five thermostat trials. [Simultaneous results](combined_degradation_validation.json) · [Cascade results](cascade_validation.json) | The selected case is exploratory. Confirm service configuration and severity before final sampling. |
| P2.8 | Controller payload applies a bounded history, an omitted SOC signal, a two-step delayed temperature and an issue-time forecast cutoff. Truncating future evidence leaves the payload identical. [Results](controller_view_validation.json) | The production controller and retrieval system require the same access boundary during integration. |
| P2.9 | A trusted worker receives only the public episode over stdin. Changing private truth leaves its output identical. The preference-only and joint-delivery branches share the same deadline and target. Their first 17 transitions match exactly, and the isolated delay lowers SOC at the common deadline. [Results](benchmark_record_validation.json) | Deployed agents and their tools require a separate access audit. |
| P2.10 | Versioned comparison matrix and package disposition for all eight primary sources. [Source audit](../../docs/research/BENCHMARK_SOURCE_AUDIT_V1.md) | External resources remain reference-only. Any future import requires pinned artifact and rights checks. |
| P2.11 | Executable public, evaluator and run-result records validate availability, field placement, shared episode identities and horizons. Feasibility and recovery eligibility are distinct and plans are run outputs. [Results](benchmark_record_validation.json) | Use the development records as the integration contract for the benchmark runner. |
| P2.12 | Seeded stratified sample selects the same candidates regardless of input order. The slate includes four candidate paraphrases and two clarification cases with rejection reasons. [Human review slate](request_review.md) · [Automated evidence](benchmark_sampling_validation.json) | All six reviewed. Zero disagreements. Development slate covers two preference strata. |
| P2.13 | Two distinct fixed schedules satisfy the original EV-only target. At the earlier deadline, even lossless home charging reaches at most 66%, below the 80% target. This bound uses two hourly intervals, 7.2 kW, 40 kWh and a 30% arrival reset. [Results](ev_feasibility_validation.json) | The original request is outside the active comfort band at reset, before control can act. Two joint witnesses restore comfort over steps 17–19 and meet the EV deadline. Comfort violation recurs at step 20. [Witness results](recovery_witness_validation.md) record candidate eligibility. [Matched disturbed witnesses](cohort_witness_validation.md) establish and freeze one reactive and one prevention development case. Unsupported cases remain undetermined. |
| P2.14 | Split checker rejects cross-split overlap in history/forecast access intervals, physical groups and paraphrase families. Four candidate physical windows and 16 derived seed/paraphrase assignments pass. Exposed draft calibration and test windows were replaced and are excluded from those roles. [Results](benchmark_sampling_validation.json) | The researcher approved the [exact allocation and test reservation](benchmark_split_review.md) on 2026-11-23. The development allocation is frozen. Held-out eligibility and scoring remain separate. |
| P2.15 | Hash manifest indexes the fixture and evidence artifacts. The outcome scorer accepts two distinct action sequences that restore comfort and meet the same EV deadline. [Manifest](benchmark_development_manifest.json) · [Development data card](../../docs/research/BENCHMARK_DEVELOPMENT_DATA_CARD.md) | [Package verification](benchmark_package_validation.md) covers deterministic development replay, the scorer and matched controls. Final method baselines, held-out eligibility and public release remain separate. |

P2.4 and P2.5 share 13 simulator runs of 72 transitions each, including initial
and final matched healthy runs. P2.7 contains 12 plant runs and four independent
predictive candidate runs. Loss and capacity variants use the simulator's
existing conversion and usable-energy accounting. No recovered source artifact
is patched or redistributed.

The separate shared-service pilot configured a 5 kW total import limit in
memory. With HVAC command 0.0, realized import stayed at or below 5 kW. With
heating command +0.6, import exceeded the limit in 24 of 48 hourly intervals
and peaked at 9.205 kW. The cascade fixture instead limits the single charger
using already-settled non-EV loads. Realized meter import stayed within the
6 kW cap plus 1e-5 kW tolerance in ten capped 24-hour runs. At a 20°C fixed
thermostat setting, the derating added one heating interval before the EV
deadline and reduced SOC from 78.03% to 75.70%. Under the same settings without
the shared cap, both variants reached 99.24%. The four settings that did not
reproduce mediation are retained. The guard fails if non-EV load alone
exceeds the cap. A longer initial trial hit this guard at step 43, so the
validated scope is the first 24 hours of the winter fixture.

Run `.venv/Scripts/python.exe scripts/simulation/replay_benchmark_development.py` to regenerate the development evidence and manifest in order. The full sequence completed successfully. Individual entry points are in `scripts/simulation`. Run
`validate_degradation.py`, `validate_plan_delivery.py`,
`validate_combined_degradation.py`, `validate_benchmark_records.py`,
`validate_benchmark_sampling.py`, `validate_ev_feasibility.py`,
`validate_cascade.py` and `validate_controller_view.py` with the
project `.venv/Scripts/python.exe`. Regenerate `build_benchmark_manifest.py`
after regenerating evidence. Private traces are development evidence and must
remain outside controller context and final test retrieval.
