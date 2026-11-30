# Interventional causal diagnosis — design (researcher decision 2026-11-30)

Status: development design, not a frozen protocol. Numerical settings marked
"development parameter" are recorded in configuration and must be justified on
fit/calibration evidence before the P8 freeze.

## Why

The current "Dynamic SCM" tracks a closed list of root-cause states with an
exact filter; the causal graph is attached only as metadata. The researcher
asked that causal diagnosis be reflected in inference and be used to improve
the controller's interventions. This design makes the structural model do
three jobs, each matching a step of Pearl's abduction–action–prediction recipe.

## The structural model

* Variables and edges: `configs/simulation/causal_graph_structure_v1.json`
  (57 nodes, 128 relations, 10 persistence relations).
* Structural equations: implemented by the Twin components — thermal
  (frozen LSTM reference + recurrent reconstruction), HVAC electrical-to-thermal
  conversion, EV charger, battery transfer, PV, fixed loads and the AC-bus
  balance (`twins/home.py`).
* A root-cause hypothesis `h` is a set of soft interventions on mechanism
  parameters (e.g. `heating_scale = 0.5`). The catalogue in
  `diagnosis/home.py` lists them; off-catalogue scenarios test what happens
  when the true mechanism change is not in the list.

## 1. Abduction — synchronize state from eligible evidence

Unchanged: Twin state is updated from public observations only
(`twins/synchronization.py`, `RecurrentThermalTwin.assimilate`). Parameters
stay frozen; only state assimilates.

## 2. Action — likelihoods under do(dispatched command)

Each hour the evidence for `h` is the probability of the settled meters under
`do(A_t = a_t)`, the command that was actually dispatched, evaluated by the
Twin with `h`'s mechanism changes. This was already how predictions were made;
what changes is how the graph is used:

* **Excitation and equivalence classes.** If two hypotheses predict the same
  meters under `do(a_t)` (within one residual scale on every channel), the
  evidence cannot separate them — e.g. heating loss while HVAC is off. The
  diagnosis now reports the *equivalence class* of the winner. If the class
  contains different cause sets the status is `confounded` (treated like
  abstain for disposition), instead of letting the prior silently pick one.
* The class is computed from interventional predictions, so it depends on the
  action taken — the same hour with a different command could have separated
  the causes. That is the hook for active probing (gate 5, RQ4): a probe is
  valuable exactly when it splits the current class.

## 3. Prediction — cause-conditioned intervention choice

* **Posterior-support candidate generation** (`candidate_generation =
  'posterior_support'`): schedule candidates are generated under every
  hypothesis in the posterior support set (smallest set covering
  `support_mass` of the belief, at most `support_max` hypotheses — development
  parameters), not only under the MAP hypothesis. Each candidate is the plan
  that would be right *if* that cause were true.
* All candidates pass the same independent admission gate, then are ranked by
  the expected (or, for `full_robust`, worst-case) counterfactual outcome
  across the posterior, lexicographically: support, EV shortfall, comfort
  degree-hours, cost.
* Default stays `'map'` so existing receipts reproduce; adopt
  `posterior_support` for `full` only after a paired development comparison.

## Deferred (tracked separately)

* Automatic value-based probe selection that splits the equivalence class
  (P5/P6 gate 5).
* Counterfactual omission replay for unnecessary-intervention scoring (P8.14).
* Continuous severity estimation (not chosen; catalogue + off-catalogue
  scenarios instead).

## Evaluation hooks

Per decision record: `equivalence_class`, `class_causes`, `confounded`,
`candidate_generation`, the hypotheses that generated each candidate, and the
ranking aggregation used. These let P8 report how often diagnosis changed the
chosen intervention, not only diagnostic accuracy.
