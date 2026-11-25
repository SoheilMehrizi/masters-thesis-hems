# P5.1 time-indexed hierarchical causal graph

The [structural specification](../../configs/simulation/causal_graph_structure_v1.json)
defines the development graph for one Alameda home. Its hierarchy groups
resident and exogenous context, sensing and evidence, prediction, execution,
and evaluation. The plant group expands into HVAC, EV, stationary storage,
PV and grid exchange. Group membership is organizational. It introduces
no shared fault or statistical independence assumption.

Boundary `t` opens the one-hour interval `[t,t+1)`. A lag-zero arrow
follows the listed within-interval phase order. A lag-one arrow goes to the
next boundary regardless of within-interval phase. Persistent nodes add
a self-edge across boundaries and may change under a scenario intervention.
Numeric persistence, disturbance dependence and structural functions are
P5.2 work. The distinction follows time-series graph terminology for
contemporaneous and lagged relations. [Runge, UAI 2020](https://proceedings.mlr.press/v124/runge20a.html)

## Main paths

| Path | Structural interpretation |
| --- | --- |
| Confirmed update → active contract → schedule and service scoring | The contract changes at confirmation. A tighter requirement can cause a service violation without a change in physical temperature or charge. |
| Eligible evidence + declared plans + forecast bias → issued forecast → scheduling | Forecast issue and target remain distinct. Future realized weather, load and PV do not enter an earlier forecast. |
| Reference parameters and Operational version → separate conditional predictions | Both use eligible inputs and hypothetical actions. The Operational mismatch enters predictions. A model-only change can affect later plant behavior through an accepted command. |
| Planned → received → validated → executed | The delivery queue can shift commands across time. Stale or missing delivery remains visible through rejection and fallback records. |
| Executed actions and plant capability → physical delivery → next state | HVAC, EV, battery and PV retain separate capability variables. Storage and temperature feedback cross interval boundaries. |
| Prediction archive and eligible observations → residuals → competing hypotheses | Residuals match units, target and availability. The graph admits multiple causes and informative missingness without treating a discrepancy as a label. |

At boundary `t`, comfort uses the active band, current temperature and
occupancy. EV SOC is scored at the confirmed deadline boundary, after
delivery from prior intervals. Meter readings from interval `t` enter
settled evidence at `t+1`. The graph distinguishes sampled, queued and
eligible observations. The current runtime allowlist provides only a subset
of possible measurements. Some physical variables are observable through
proxies. Actual degradation parameters, future realizations and privileged
feasibility stay private. The evaluator node has incoming edges only.
[Observation timing and access](../../reports/setup/twin_synchronization_validation.md)

## Dependencies and counterfactual scope

The three selected simultaneous scenarios set separate structural inputs:
HVAC capacity and PV forecast bias, usable battery capacity and Operational
efficiency mismatch, or confirmed EV deadline and delivery delay. Shared
symptoms can make these cases difficult to distinguish. A fault may persist
without implying that another mechanism is present.

The scoped HVAC-to-EV cascade follows thermal delivery and next-state
feedback through continued HVAC demand. Settled non-EV power can constrain
EV charging within the interval where the validated shared-load guard is
active. That edge is conditional. The graph places no universal direct
arrow from HVAC capacity loss to EV equipment failure.
[Cascade evidence](../../reports/setup/p2_development_status.md)

The battery factorial shows that an efficiency loss and a matching model
mismatch can produce near-zero residual. This graph specifies which
mechanisms can affect the same discrepancy. Identifiability, quantitative
dependence, likelihoods and abstention thresholds remain P5 follow-on work.
The diagnostic node can represent simultaneous hypotheses, an unmodeled
cause, and abstention when evidence is insufficient.
[Paired witness](../../reports/setup/twin_separation_validation.md)

The initial P5.1 verification passed for 54 nodes and 124 relations, including
lagged persistence. It checked node references, phase and lag ordering,
evaluator isolation, and the conditional shared-load edge.
Mechanism and intervention validation, uncertainty metadata and the
dashboard contract are covered in later P5 tasks. [P5.2 mechanism specification](DYNAMIC_SCM_MECHANISMS.md)
records the structural refinements and causal assumptions.
