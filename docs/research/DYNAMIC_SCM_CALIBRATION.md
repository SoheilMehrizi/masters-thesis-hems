# P5.4 evidence likelihoods, priors and calibration

Defined on 2026-11-24 for the approved joint diagnostic filter. A likelihood
describes the probability or density of an **eligible evidence block** under
one joint regime and its operating context. A residual's sign or magnitude
alone is neither a mechanism label nor a calibrated probability.

## Evidence likelihood specification

| Block | Proposed treatment | Current evidence status |
| --- | --- | --- |
| Confirmed preference and authority | Condition every applicable regime on the same confirmed contract and action authority. Use confirmation and plan versions as discrete context. | Approved versions and fixture gates exist. Inferred intent cannot introduce a hard requirement. |
| Plan receipt, validation and execution | Use a categorical likelihood for eligible receipt, version, rejection and acknowledgement outcomes, conditioned on the available command and deadline. Reserve structural zeros for contradictions under an audited deterministic rule. | P2 delivery witnesses cover one EV fixture. Runtime acknowledgement coverage and error rates remain to be audited. |
| Settled forecast discrepancies | Fit a heavy-tailed continuous density for a matched observation-minus-forecast residual, by quantity, lead and forecast mode. Condition on eligible weather/load context where support permits. | Outdoor temperature has a permitted scored residual. PV and fixed-load forecasts lack direct controller measurements, so their runtime likelihoods remain unsupported. |
| Twin and equipment discrepancies | Use action-conditioned, joint residual blocks for model and plant mismatch where both prediction and measurement are available. Model related residuals jointly or preselect a representative with documented information loss. | Thermal predictions abstain on the current runtime view. Battery terminal transfers used by the P4.7 factorial are evaluator evidence. Neither supplies a calibrated runtime likelihood for those mechanisms. |
| Missing, delayed or conflicting evidence | Retain availability and explicit missingness. Marginalize missing dimensions. When supported by an audit, model the mask as a separate outcome conditioned on the measurement mechanism and context. | The current delay/mask fixtures test information access. They do not estimate sensor failure rates. |

Use one likelihood bundle per decision boundary. Include feature units,
source and arrival time, model/forecast versions, and contributing evidence
IDs. Choose one eligible forecast per target and lead when overlapping
forecasts would duplicate an observation. Avoid multiplying a residual
by its parent observations, repeated measurements, or two Twin residuals
that share a target unless the joint likelihood accounts for them.
Serial dependence also needs a justified transition or observation model.

For a continuous scalar residual, the pilot uses Student t log density
with location, scale and degrees of freedom supplied by the likelihood
version. Pass log densities directly to the filter, which shifts the
scores before combining them with the prior. This preserves finite
support even when the corresponding linear weight would round to zero.
A structural zero represents an audited impossible event.
Insufficient data yields unsupported evidence. A missing block contributes
no likelihood update when its availability is deliberately masked and
uninformative under the tested regimes. Where availability may itself
identify a cause, its likelihood requires separate validation.

## Prior specification

Use a joint catalog rather than multiplying per-cause frequencies.
For supported regimes \(s\), the development prior proposal is
\(p_0(s)=(n_s+\alpha q_s)/(\sum_j n_j+\alpha)\). Counts \(n_s\) use
eligible training physical groups under the declared scenario mixture.
The base mass \(q_s\) is positive on admissible regimes and \(\alpha>0\)
records the smoothing strength. Keep healthy and simultaneous regimes
in the supported catalog where applicable, and preserve provisional
support for unmodeled causes before testing novelty and abstention.
Counts and base mass are explicit inputs. Current fixture counts
describe staged benchmark sampling, so they do not estimate household
incidence. The weather pilot balances the two staged regimes and varies
the prior for sensitivity. A usable deployment prior needs independent
prevalence evidence or explicitly elicited assumptions.

No label, severity or hidden event time is supplied as runtime context.
Evidence of isolation or a known physical prohibition can justify
removing a regime under documented conditions. Sparse or missing
examples alone cannot justify zero prior mass. Transition probabilities
and simultaneous-cause dependence are P5.5 work. Unknown and abstention
decision rules are P5.6 work.

## Calibration procedure

1. Freeze evidence definitions, grouping and candidate likelihood families
   before fitting. Use the allowed fit split to fit centers, scales,
   categorical counts or joint covariance. Use whole physical groups
   as units. Seeds, paraphrases, multiple targets and matched variants
   within a group do not supply separate independent groups.
2. Carry fit parameters unchanged into the disjoint calibration split.
   Audit timing, missingness and support. Compare held-out Brier score
   and log loss with a prior-only reference, and examine reliability
   and predictive interval coverage where sample sizes support it.
   Tabulate by operating context and cause assignment. Use grouped
   uncertainty intervals when enough independent groups are available.
   [Gneiting and Raftery on proper scoring rules](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf)
3. Treat calibration findings as development evidence. Fix failures by
   predeclaring a revised context or likelihood family and checking it on
   eligible validation data. Do not claim calibrated confidence when
   coverage is absent. Freeze the chosen representation, priors,
   likelihoods, provenance, policy and supported regimes before the
   reserved test split is opened.

## Outdoor-temperature pilot

A single forecast-only comparison used the same weather trajectory for
nominal and +2 °C issued forecasts. The fit window was winter row 240 and
the calibration window was spring row 2568. Each window contributed
eight unique target intervals, one lead per target, at seed 2022. Each
target had a pair of residuals. The actual residuals came through the
controller projection and the P4.4 target/availability matcher.

The pilot separately uses the fit medians as locations. Scale is the
pooled median absolute centered deviation multiplied by 1.4826 and
floored at 0.5 °C. It uses four degrees of freedom. These choices are
provisional. The fitted locations were −0.85 °C and −2.85 °C, with the
0.5 °C floor active. Spring medians shifted to +3.35 °C and +1.35 °C.

| Prior probability of warm forecast | Prior-only Brier | Residual model Brier | Residual model log loss |
| ---: | ---: | ---: | ---: |
| 0.10 | 0.4100 | 0.4941 | 2.6225 |
| 0.50 | 0.2500 | 0.4586 | 1.6088 |
| 0.90 | 0.4100 | 0.4019 | 1.0317 |

At the balanced prior the fitted likelihood performed worse than the
prior alone. The pooled winter location did not transfer to this spring
window. These paired descriptive results rule out adopting this fit as
a default runtime likelihood. More representative context coverage and
independent groups are needed before selecting final parameters. This
pilot leaves the reserved test window untouched.

Repeat with the prepared simulator environment.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_scm_likelihood_pilot.py
~~~

The [receipt](../../reports/setup/scm_likelihood_pilot.json) records
paired residual IDs, inputs, fit parameters and the sensitivity scores.

### Issue-time check for the declared Alameda generator

The fixture forecaster copies the outdoor temperature from a known
daily-lag source, with previous-interval persistence at episode start.
When that rule is declared, the issue-time check compares the issued
temperature with the corresponding public weather reading. It reports
the source step, arrival time and discrepancy without waiting for the
target to settle. Missing source data or an unsupported generator yields
an explicit unsupported result. The runner retained enough history for
the daily lag and repeated the check with the weather channel masked.

The check classified all eight nominal and eight injected +2 °C forecasts
in each of the winter and spring windows. This is a consistency check for
one declared algorithm. Probabilistic weather diagnosis for forecasts
from other producers still requires representative windows and a
calibrated likelihood. The settled-residual pilot scores are retained in
the same receipt.
