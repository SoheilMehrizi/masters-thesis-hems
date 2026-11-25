# HEMS Recovery Benchmark development data card

Status as of 2026-11-23 is development. The fixtures exercise the simulation
and scoring contracts before controller evaluation. The unit is a seeded
hourly episode for one simulated Alameda home with HVAC, PV, stationary
storage, EV charging and fixed load. Case comparisons use matched windows and
the pinned CityLearn 3.2.0 source. The EV schedule and tariff are synthetic.

| Record | Purpose and access |
| --- | --- |
| Controller episode | English request, confirmed constraints, allowed operations, hardware limits and permitted measurements. History and forecasts use a decision cutoff. |
| Evaluator record | Scenario mechanisms, paired reference, feasibility and recovery eligibility. Full simulator traces and future realizations are evaluator evidence. |
| Result | Method status and any selected interventions and plans. |

The [development manifest](../../reports/setup/benchmark_development_manifest.json)
pins fixture and evidence hashes. The [status report](../../reports/setup/p2_development_status.md)
links validator entry points and task-specific limitations. The recovered input
package stays in the local setup. The development package incorporates no
external benchmark examples. The [source audit](BENCHMARK_SOURCE_AUDIT_V1.md)
records potential overlap and rights checks. Package visibility and rights for
redistribution of simulator-derived traces require review before release.

The four [approved development split windows](../../configs/simulation/benchmark_split_candidate_v1.json)
pass a physical interval overlap check with history and forecast margins.
Their seeds and paraphrases inherit the physical group. Six English request
interpretations received human approval. Final trial counts and held-out
eligibility remain open. The project
tracks independent feasibility evidence, including two distinct EV charging
schedules that pass the same target and a conditional lossless upper bound for
an earlier deadline. The original occupied-band request starts outside the
active band at reset. Recovery eligibility requires a separate witness. The
fixed-action fixture outputs are simulator validation evidence. The local
[package](BENCHMARK_PACKAGE_README.md) includes matched controls and verified
witnesses for one reactive and one prevention case. Held-out controller comparisons
and public dataset claims require the final experiment manifest and follow-on
evaluation gates.
