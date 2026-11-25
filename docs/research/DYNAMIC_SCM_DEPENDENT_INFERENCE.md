# P5.5 dependent, simultaneous-cause belief inference

The [inference API](../../src/hems_sim/diagnosis/dependent_inference.py)
combines the [joint-state filter](DYNAMIC_SCM_INFERENCE.md) with versioned
parameters and public evidence lineage. A parameter set binds a catalog
and joint prior to sparse transition rows for each declared public
context. A transition uses the source cutoff's context. The destination
cutoff's context determines which likelihood versions are eligible.
An undeclared context requires a supported parameter set before inference
can advance.

Initialize one state per episode, call `advance` for each elapsed step
and call `condition` with the available joint block, if any. The block
binds the episode, decision step, parameter ID, context, likelihood
version, evidence IDs and their public sources. A trusted scorer supplies
one weight per state in catalog order, using the log representation for
density scores. Multiple views of a reading can
share a source in that block when scored jointly. After assimilation,
a later block cannot use that source again, even with a different
evidence ID. The P4.4 adapter identifies a residual's parent reading by
its public channel and source step within the episode, independent of
arrival time. The adapter accepts computed residuals backed by available
controller observations within the same episode. Callers are responsible for complete parent
lineage when preparing other evidence types.

`prior_only`, `evidence_unsupported` and `inconsistent_evidence` retain
the predicted belief. A missing block yields `prior_only` before any
successful update at that cutoff. These outcomes do not consume the
sources. A successful update yields `conditioned` and records the
assimilated sources. The readout reports mass per joint state, per cause,
for any requested intersection, and for unmodeled regimes. A joint
event sums compatible states directly.

Five check groups passed. In the synthetic battery/model example,
the dispatch context permits a move from healthy to the simultaneous
regime and makes model mismatch more likely when efficiency loss is
already present. The hold context preserves the prior state.
A synthetic ambiguous signature gives healthy and simultaneous regimes
equal likelihood, preserving their predictive odds while downweighting
the single-cause states. The resulting joint mass is 0.3797 versus
0.1641 from multiplying the marginals. The fixture is motivated by the
[P4.7 cancellation witness](../../reports/setup/twin_separation_validation.md).
That witness uses evaluator-only terminal transfers. Its measurements
were excluded from likelihood inputs.

The validation also feeds a real controller-projected P4.4 residual
into the lineage adapter. It retains the public provenance and returns
`evidence_unsupported` for the [P5.4 weather pilot](DYNAMIC_SCM_CALIBRATION.md).
The joint priors, transition rows and accepted weights in the validation
are synthetic. Runtime parameter calibration, decision thresholds and
identifiability evaluation remain open. P5.6 covers unknown-cause and
abstention decisions.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_dependent_inference.py
~~~

The [validation receipt](../../reports/setup/dependent_inference_validation.json)
records the masses and provenance IDs.
