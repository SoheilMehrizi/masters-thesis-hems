# P5.3 joint-state inference representation

The researcher approved an exact forward filter as the initial inference
representation on 2026-11-24. The filter operates over a
finite catalog of **joint diagnostic regimes**. The catalog names its
structural graph version and can include healthy, single-cause,
simultaneous-cause and unmodeled regimes. A regime can also distinguish
latent severity or duration where later modeling justifies it. Confirmed
preferences, issued model versions and eligible commands are context.

Let \(K_t(i,j)=P(s_{t+1}=j\mid s_t=i,c_t)\) be the sparse regime
transition for the permitted context \(c_t\). Let \(b_t\) be the current
belief and \(L_{t+1}(j)\) one joint likelihood for all newly assimilated
evidence available at the next decision. First predict
\(\bar b_{t+1}(j)=\sum_i b_t(i)K_t(i,j)\). Then normalize the elementwise
product \(\bar b_{t+1}(j)L_{t+1}(j)\) to obtain \(b_{t+1}\).

An explicit joint assignment lets transitions introduce or preserve
dependent causes. Marginals and intersections come from sums over the
joint posterior. Missing evidence leaves the filter at the predicted
distribution. Zero support yields an explicit inconsistent-evidence
status. Unmodeled regimes hold probability if supported by the catalog,
independently of the later decision to abstain.

The implementation uses normalized log probabilities. It validates
priors and transition rows, checks state-space and decision boundaries,
and rejects future evidence or exact evidence-ID reuse. One joint
likelihood is accepted per boundary. The likelihood builder must handle
correlated evidence and shared provenance. A residual and the raw
readings used to compute it cannot be treated as independent by default.

The proposed approximation is first-order dynamics conditional on the
catalog and declared context. Persistent durations, latent regimes or
older evidence may require additional state. Exact filtering sums over
the supplied sparse transitions. The joint catalog can grow rapidly as
causes and regimes are added. Start with a small auditable catalog and
test omitted support before considering approximations.
[Ghahramani and Jordan on joint hidden-state inference](https://mlg.eng.cam.ac.uk/pub/pdf/GhaJor97a.pdf)

The filter is the probabilistic interface to the
[structural mechanisms](DYNAMIC_SCM_MECHANISMS.md). Conditioning a
transition table on an observed action does not identify its causal
effect by itself. Intervention claims still require explicit mechanism
replacements and validation. The adapted Bayesian diagnostic baseline
retains its separate source scope.

Twelve synthetic checks passed. Two filtering steps matched independent
path enumeration. A simultaneous state's posterior mass was 0.5333,
while the product of its single-cause marginals was 0.4444. These are
hand-chosen arithmetic witnesses. The run also checked temporal rejection,
neutral and inconsistent evidence, and recovery after extreme likelihood
ratios. A follow-up regression preserves finite support through a log
score of −1000 and recovers the expected belief from later evidence.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_joint_filter.py
~~~

The [receipt](../../reports/setup/joint_filter_validation.json) records
the results. P5.3 is complete for development. P5.4–P5.6 will define
actual likelihoods, priors, cause dependencies and decision thresholds.
