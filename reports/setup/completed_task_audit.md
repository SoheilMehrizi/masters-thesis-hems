# Completed-task audit

Audited the 48 checked tasks from P0.1 through P5.5 on 2026-11-24.
The audit checked completion evidence, reran the local validation paths,
and added regression cases for the defects below. Results are reported
within each task's documented completion scope.

| Area | Defect | Correction and evidence |
| --- | --- | --- |
| P2.8 delayed observations | The projection validated the current value before applying its release delay. A nonfinite unreleased value could stop the current decision. A scheduled delayed reading disappeared if there was no row at its arrival boundary. | The projection reads only the visible channels at their respective source steps. Both cases now pass. [Controller-view checks](controller_view_validation.json) |
| P2.14 split gate | The gate accepted fractional indices and allowed a negative forecast row budget to shrink the approved access envelope. | Require integer rows and valid row budgets. All 16 assignments and 55 rejection checks passed. [Split checks](benchmark_split_validation.json) |
| P3.2–P3.3 dispatch | The independent validator could accept an infinite thermal prediction when no comfort band applied. A direct-model proposal could also overflow while deriving its dispatch balances. | Reject nonfinite predictions, derived balances and costs before execution. The MILP validation now includes an explicit zero-command regression. [MILP checks](mpc_development_validation.json) · [Direct scheduler checks](direct_llm_development_validation.json) |
| P3.3 model transport | A truncated HTTP response could raise a transport exception beyond the scheduling fallback. | Classify incomplete HTTP reads as provider failures. The regression checks that no command is sent. [Direct scheduler checks](direct_llm_development_validation.json) |
| P5.3–P5.4 likelihood support | Conversion to linear weights silently mapped some finite scores to zero. A common extreme log score could erase differences in the prior during normalization. | Filter density scores in log space and keep impossible states explicit. Later counterevidence recovers the expected belief after a score of −1000. [Joint-filter checks](joint_filter_validation.json) · [Replayed calibration pilot](scm_likelihood_pilot.json) |
| P5.5 provenance | Mutable parameter collections could change transition behavior under an existing parameter ID. A residual could carry a public observation from before the episode even if the residual was evaluated inside it. | Require immutable parameter collections and check the observation source step against the episode. [Dependent-inference checks](dependent_inference_validation.json) |

## Verification by phase

- **P0** — The five approved design specifications and every completed
  implementation task's recorded evidence were present. The literature
  validator reported 29 of 29 articles available and zero errors.
- **P1** — Simulator setup and artifact verification passed. Replayed
  annual sizing, EV/tariff, episode, seasonal, energy-balance and KPI
  checks passed.
- **P2** — Development replay passed. The package builder verified the
  regenerated evidence hashes and rebuilt the bundle with 71 checksummed files. The
  scorer retained multiple valid plans and the test allocation stayed
  reserved. [Package verification](benchmark_package_validation.json)
- **P3** — The rule-based, MILP, direct scheduling, both LA-UPAHEM
  budgets, El Makroum and matched healthy-operation checks passed at
  their stated development scopes. The direct scheduling and agentic
  evaluation used scripted replies. The earlier live synthetic receipt
  remains separate. [Baseline fidelity and limits](../../docs/research/BASELINE_FIDELITY.md)
- **P4** — Reference and Operational Twin, synchronization, residual,
  rollout, calibration lifecycle and separation checks passed.
  [Separation checks](twin_separation_validation.md)
- **P5** — Inspected 57 graph nodes and 128 explicit relations, plus 10
  declared persistence relations. Verified node references, lag and
  phase order, and the evaluator-only sink. The joint filter, likelihood
  pilot and dependent-inference validators passed. [Mechanism specification](../../docs/research/DYNAMIC_SCM_MECHANISMS.md)

The full eight-test unit suite passed with local preview loopback
enabled. The restricted Windows run rejected the local socket connection.
The loopback rerun confirmed normal preview behavior.

## Open research validation

The MPC thermal calibration still falls short on comfort predictions.
The LA-UPAHEM pilots still show no improvement after the warmer
preference update. The weather likelihood still scores worse than
the prior alone under the balanced prior on the spring calibration
window. These are reproduced development results. The current Twin
thermal runtime inputs remain incomplete.

Final comparative runs still require a validated thermal model and
frozen budgets, plus live evaluation for the model-based methods.
Runtime causal priors, transitions and likelihoods still require
calibration. The audit used development data, with no fresh live model
requests or reserved-test execution. Unknown-cause and abstention
thresholds remain P5.6 work.

## Follow-up experiments

- **Weather** — An issue-time consistency check detected all 16 injected
  warm forecasts across winter and spring and accepted all 16 nominal
  forecasts. It uses the public source reading for the declared fixture
  algorithm. The original settled-residual likelihood still underperformed
  the balanced prior. [Weather receipt](scm_likelihood_pilot.json)
- **MPC thermal model** — A public-history candidate reduced six-hour
  error relative to the provisional coefficients. Its spring one-hour
  error increased and it still produced false in-band predictions.
  Final HVAC comparisons require stronger inputs and an independently
  approved comfort-prediction acceptance criterion.
  [Thermal receipt](contextual_thermal_pilot.json)
- **LA-UPAHEM** — On the revised spring band, both one-episode actors
  requested cooling at every controllable interval while the house was
  below its band. The existing gate blocked all 58 requests. The hybrid
  with the thermostat lowered the comfort burden and increased import
  cost in both windows. The summer standalone thermostat had the lowest
  comfort burden among these policies. [Adaptation receipt](upahem_revised_band_fit1_diagnostics.json)

An EV-only live pilot can use the existing model-backed scheduler scopes
and the confirmed EV constraints. The development call budgets provide a
starting point for review. Direct scheduling uses one request per eligible
decision, up to 14 on the matched EV fixture. El Makroum uses one six-call
commitment per episode. Both need a confirmed live model, spending ceiling,
and an explicit pilot run roster before execution. The local audit shell
had no configured model API key. The reserved test window remains outside
the follow-up experiments.
