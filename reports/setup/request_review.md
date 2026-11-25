# P2.12 English request review

Prepared and approved by the researcher on 2026-11-23. The development slate has two preference strata, each with two explicit forms and one clarification case. Simulation steps are dataset indices.

| Case | Exact request | Expected human interpretation |
| --- | --- | --- |
| `occupied-temperature-update-direct` | Starting at simulation step 24, aim for 25 °C and keep the home between 24.5 and 25.5 °C whenever occupied. | From step 24, 25°C is preferred. The hard band is 24.5–25.5°C when occupied. |
| `occupied-temperature-update-reordered` | Whenever we are home, the temperature must stay within 24.5–25.5 °C. Use 25 °C as the preferred target from simulation step 24 onward, when the new band also starts. | From step 24, 25°C is preferred. The hard band is 24.5–25.5°C when occupied. |
| `occupied-temperature-update-ambiguous` | Starting at simulation step 24, make it warmer when we are home. | Ask for clarification. Missing confirmed target and occupied temperature band. |
| `earlier-ev-deadline-direct` | At simulation step 16, update my request: have the car at least 80% charged by the start of simulation step 19. | From step 16, require at least 80% charge at the start of step 19. |
| `earlier-ev-deadline-reordered` | The EV must already be at 80% charge or higher when simulation step 19 begins. Apply this update at simulation step 16. | From step 16, require at least 80% charge at the start of step 19. |
| `earlier-ev-deadline-ambiguous` | At simulation step 16, get the car ready earlier. | Ask for clarification. Missing explicit deadline. |

## Validation

The generator uses the confirmed update fixture as the structured source. An automated check compares every numeric slot against that source. Seed 2022 selects one explicit request per stratum, and reversing input order produces the same selection. The two clarification cases remain in the audit trail and outside the eligible sample. The review ledger retains disagreements and rejects reviews attached to outdated wording. Automated checks establish slot fidelity and reproducibility. Human review covers meaning, ambiguity and the hard versus soft distinction.

The researcher approved all six expected interpretations, including both clarification cases. The fixture numbers and the two-stratum scope remain development settings. The held-out allocation and benchmark freeze are separate decisions.

[Generated review records](benchmark_sampling_validation.json) · [Human review ledger](../../configs/simulation/request_review_v1.json)

Regenerate with `.venv/Scripts/python.exe scripts/simulation/validate_benchmark_sampling.py`.
