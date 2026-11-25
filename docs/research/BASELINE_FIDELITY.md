# P3.7 baseline fidelity and reproduction register

Recorded 2026-11-24. This register covers the development controllers and
matched experiments completed in P3. Final method selection, numerical
budgets, and held-out comparisons follow the
[evaluation specification](EVALUATION_SPECIFICATION.md).

## Methods and evidence

| Method | Fidelity and role | Development evidence | Limits for comparison |
| --- | --- | --- | --- |
| Rule-based HEMS | Project-defined reference and confirmed core method. HVAC uses room and outdoor temperature feedback. The EV fast-charges while connected and below target. The stationary battery stays idle. | Six named fixture runs and exact replay of the winter case. [Validation](../../reports/setup/rule_based_validation.md) | Fixed rules use no tariff optimization. Frequent comfort violations and both failed development cohort outcomes are retained. |
| Optimizer-only MPC/MILP | Project implementation of the approved hourly cost objective, hard constraints, independent validator and first-interval execution. It is a confirmed core method. | Eleven formulation checks, a repeated EV-only pilot and a joint HVAC/battery dispatch. [Formulation and calibration](MPC_MILP_FORMULATION.md) | Thermal coefficients remain provisional. The joint dispatch exceeded the actual upper comfort bound, and neither audited thermal fit was adopted. Thermal comparison needs a validated replacement. |
| Direct LLM scheduler | Project-defined P8.7 comparison. The model proposes powers from the typed request. The independent validator checks the result. | Nineteen offline checks, including a mixed HVAC/EV fixture and persistent credential selection, and one accepted live synthetic GapGPT schedule. The [first live attempt](../../reports/setup/direct_llm_live_smoke_prompt_v1.json) abstained. [Implementation](DIRECT_LLM_SCHEDULING.md) · [Accepted receipt](../../reports/setup/direct_llm_live_smoke.json) | The CityLearn rollout used scripted replies. The accepted live test sent one two-interval EV request and executed no commands. This method is separate from diagnosis-free replanning, which retains the optimizer. |
| LA-UPAHEM adaptation | Approved supplementary HVAC and stationary-battery preference adaptation. Keeps generation, evaluation, analysis, search and SAC actor warm starts. Uses typed reward weights and one derived feature in place of generated Python. | Two scripted training budgets under a matched preference update. [Scope, paper mapping and results](LA_UPAHEM_ADAPTATION.md) | Hourly Alameda, smaller SAC, actor-only transfer, cost/comfort rewards and EV idle differ from the source setting. Neither budget improved revised-band comfort. Reproduction is limited to the named mechanisms. |
| El Makroum adaptation | Approved supplementary EV-only scheduling. Keeps tariff and deadline tools, a contiguous-window calculator, specialist delegation, commit and finish. | Fourteen checks and one validated nominal winter pilot. [Scope, source mapping and results](EL_MAKROUM_ADAPTATION.md) | Uses an hourly Alameda tariff, confirmed SOC/deadline and a fractional last charging interval. The published appliance set, calendar service, external tariffs and multi-appliance results are outside this reproduction. |

The matched P3 runners cover these controller paths. The full system and
diagnosis-free replanning, the adapted diagnostic baselines, and contribution
ablations retain their separately specified implementation and evaluation
scope. Methods are eligible for a comparison only within overlapping tasks
and information access.

## Shared tasks and matching

| Task | Compared paths and matching | Measured outcomes |
| --- | --- | --- |
| Healthy EV service | Rule-based, MILP, scripted direct scheduler and scripted El Makroum. Winter row 0 and summer development row 4344, seeds 2022 and 2023. Same initial EV energy, nominal 7.2 kW charger, measured connection, published synthetic tariff, declared departure and 80% minimum target. HVAC and battery commands idle. | Departure SOC, measured EV grid energy, household imports and exports, gross EV tariff charge, net household import cost and fallback intervals. Scoring covers the 14 controlled intervals per run. |
| Healthy thermal and storage | Rule-based and scripted LA-UPAHEM. Same summer development window, two seeds, and a declared full-window 22.5–23.5 °C band. EV idle. The actor is fitted and selected on separate windows before evaluation. | Comfort violation count, degree-hours and import cost over 72 intervals, including HVAC warm-up. |
| Confirmed warmer preference | Frozen original LA-UPAHEM actor and retrained actor under the same 24.5–25.5 °C contract, spring calibration window, nominal plant, seed and command guard. The change is applied at episode reset for the offline retraining comparison. | Same comfort and cost measures, actor transfer hashes and candidate fit times. Calibration also drives model selection, so these are development diagnostics. |

The [matched healthy report](../../reports/setup/healthy_baseline_evaluation.md)
records 16 EV runs and four thermal evaluation runs. All EV methods met the
minimum target. Departure SOC varied substantially across policies, so costs
describe operation under a common minimum service requirement. Neither
thermal method maintained its band. SAC had lower import cost and fewer
violation intervals but greater temperature deviation on each seed. The
model-backed simulation runs used scripted providers. The reserved test
window and generalization recipe remain outside the P3 comparisons.

## Budgets and reproduction

| Method | Development budget recorded |
| --- | --- |
| Rule-based | One deterministic rule evaluation per interval. No model or solver calls. HVAC actuation starts at local step 14. |
| MILP | One SciPy 1.17.1/HiGHS solve per eligible interval, with a five-second solver limit, then independent first-action validation. The EV pilot extends through the declared deadline. |
| Direct LLM | One model request per eligible decision, no retry. Phase P3 uses a 45-second HTTP timeout. The accepted Responses API fixture requested `gapgpt-qwen-3.6` and the gateway reported `qwen3.6-35b-a3b`. The `direct-schedule-v2` receipt records 877 input tokens, 162 output tokens and 3.53 seconds. |
| LA-UPAHEM | Two rounds, two candidate fits per round, one calibration episode per candidate. The preference-update pilot uses one or four fit episodes per candidate at 72 intervals each, on seed 2022. Each budget uses 14 scripted role calls across two bands. The thermal comparison uses one fit episode per candidate and repeats the fit and evaluation for each seed. |
| El Makroum | One six-call commitment in the nominal EV fixture, with five orchestration calls and one specialist call. The deterministic gate checks the retained window at all 14 control boundaries. |

Scripted reply token counts are fixture metadata. Provider costs, token
comparisons and latency ranking require live runs. Before final evaluation,
freeze the split, seed/episode roster, common constraints, device limits,
forecast issue policy, model IDs, prompts, solver and validator settings,
SAC training budgets, and the policy for timeouts and fallback. Record
calls, wall time, tokens, solver and training effort, and model charges
independently of physical outcomes. Score realized effects even when a
controller abstains, produces no plan, or violates a requirement.

Use the [prepared project environment](../../README.md) and
[locked simulator dependencies](../../environments/simulation/requirements.lock)
with the recovered local artifacts. Commands below run from the repository
root in PowerShell.

```powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_rule_based.py
.\.venv\Scripts\python.exe scripts/simulation/validate_mpc.py
.\.venv\Scripts\python.exe scripts/simulation/calibrate_mpc.py
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py
.\.venv\Scripts\python.exe scripts/simulation/validate_upahem.py
.\.venv\Scripts\python.exe scripts/simulation/validate_upahem.py --fit-episodes 4
.\.venv\Scripts\python.exe scripts/simulation/validate_makroum.py
.\.venv\Scripts\python.exe scripts/simulation/evaluate_healthy_baselines.py
.\.venv\Scripts\python.exe scripts/simulation/evaluate_healthy_thermal.py
```

The commands above are offline. To repeat the single live synthetic smoke
test, use the project-local credential procedure in the
[direct scheduler instructions](DIRECT_LLM_SCHEDULING.md). Save exploratory
live results with the provider-reported model and prompt version. Exact
repeatability applies only where the associated evidence records it.
