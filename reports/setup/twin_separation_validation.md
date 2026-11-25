# P4.7 plant, Twin and evaluator separation

Completed on 2026-11-24. Four nominal-window CityLearn runs crossed a
healthy battery or a simulated battery efficiency loss with a nominal or
mismatched Operational Twin. At interval 17, the stressed plant's
one-way conversion efficiency was set to 80% of nominal. Independently,
the model mismatch used an explicitly selected Operational candidate
with the same multiplier. The Reference Twin and active Operational
version stayed fixed.

All four runs had identical commands and public pre-event inputs. The
two model versions produced identical plant trajectories within each
plant condition. The equipment change affected the settled measured
battery energy and the next public state. The candidate changed only
the Operational prediction from the common opening state.

| Plant | Operational prediction | Observed settled energy | Predicted settled energy | Observed minus predicted |
| --- | --- | ---: | ---: | ---: |
| Healthy | Nominal | 1.898874 kWh | 1.898874 kWh | ≈0 kWh |
| Healthy | Efficiency mismatch | 1.898874 kWh | 1.806320 kWh | +0.092554 kWh |
| Efficiency loss | Nominal | 1.806320 kWh | 1.898874 kWh | −0.092554 kWh |
| Efficiency loss | Efficiency mismatch | 1.806320 kWh | 1.806320 kWh | ≈0 kWh |

The paired matching cases illustrate why residuals alone cannot establish
plant health. These values use a separately verified 0.5 kWh terminal
transfer and are evaluator evidence. The runtime view still lacks direct
terminal transfer measurements. Both thermal predictors retained their
missing-evidence status on this controller view.

In a separate audit, changing the private truth label and recovery
eligibility sent byte-identical public views to two independent trusted
worker processes. The workers emitted identical digests of their
synchronized state, rollout and prediction records. This verifies the
fixture input boundary for the trusted workers. Arbitrary-code isolation
and deployed access controls remain integration work.

Ten checks passed over 84 controlled intervals. The fixture is bounded
to one nominal winter window and one battery mechanism. P4 is complete
at this development scope. M4 also requires the P5 causal diagnosis
implementation and validation.

Run `./.venv/Scripts/python.exe scripts/simulation/validate_twin_separation.py`.
The [receipt](twin_separation_validation.json) retains the four trajectories,
model versions, paired outcomes and worker evidence.
