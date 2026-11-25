# P5.2 structural mechanisms, hidden states and causal assumptions

Specified on 2026-11-24 for the hourly Custom Alameda development home.
The [graph](../../configs/simulation/causal_graph_structure_v1.json) defines
parent sets and time ordering. This document defines the structural
assignments those arrows mean. Symbols refer to simulator mechanisms or
explicit approximations as indicated. Probability distributions, priors
and numerical policies are subsequent tasks.

## Time, state and structural assignments

Boundary \(t\) opens interval \([t,t+1)\). A commanded power in kW and a
settled interval energy in kWh differ by multiplication by the one-hour
duration \(\Delta\). Superscript \(+\) means the positive part. \(q^h\) denotes
delivered thermal energy. \(e^h,e^e,b\) denote electrical terminal energy
at HVAC, EV charger and stationary battery. Battery transfer \(b\) is
positive on charge and negative on discharge. PV generation \(g\) is
nonnegative. \(u_t^p,u_t^r,u_t^v,u_t^x\) are planned, received, validated
and executed commands. The confirmed contract \(c_t\) contains its version,
active comfort limits, declared departure, target and objectives.

| Mechanism | Assignment and boundary |
| --- | --- |
| Contract | \(c_t=\operatorname{Apply}(c_{t-1},\mathrm{confirmation}_t)\). It carries forward unless a new approved version takes effect. A planned action or observed violation alone cannot revise it. |
| HVAC delivery and thermal state | \(q^h_t=f_h(u^x_t,K^h_t,T_t,w_t,\mathrm{mode}_t)\), with a distinct settled electrical use \(e^h_t\). \( (T_{t+1},h_{t+1})=f_T(T_t,h_t,q^h_t,w_t,o_t,U^T_t)\) after warm-up, where \(h_t\) includes the history buffer and recurrent state. Weather \(w_t\) carries temperature and irradiance, and \(o_t\) represents occupancy. The native LSTM and mode gates are preserved. Commands do not control demand in local intervals 0–13. The first thermal prediction settles during interval 13 and is available at 14. |
| Stationary battery | Compute \(B_t^{pre}=(1-\lambda_t)B_t\) when standby applies. With one-way efficiency \(\eta^b_t\) evaluated at settled transfer magnitude, \(B_{t+1}=B_t^{pre}+b_t^+\eta^b_t-(-b_t)^+/\eta^b_t\). The plant first limits \(b_t\) using requested action, current energy, power and usable capacity. Onset cases preserve stored kWh and require capacity-compatible opening energy. Track usable capacity \(C_t^b\) separately from the nominal SOC denominator. Native throughput-related aging can update \(C_{t+1}^b\); the fixed-capacity Twin omits that law. |
| EV | \(e^e_t=0\) when unplugged. While connected, bound the delivered energy by the execution request, charger rating, storage headroom and applicable service limit. During a connected session use \(E_{t+1}^- = E_t+\eta_t^e e^e_t\), where \(\eta_t^e\) combines charger and effective battery conversion. At an arrival apply the separately modeled arrival energy. A departure uses the settled energy belonging to that session. Arrival and deadline coincidence is outside the initial fixtures. |
| PV, meter and tariff | \(g_t=f_{\mathrm{PV}}(w_t,K^{pv}_t)\) uses the audited per-kW profile and current capability. Household exchange is \(n_t=e^{fixed}_t+e^h_t+b_t+e^e_t-g_t\), where \(e^{fixed}_t\) includes any settled non-flexible auxiliary consumption for this balance. This accounting aggregate is distinct from an individual fixed-load forecast channel. Cost is \(\pi_t^{in}n_t^+-\pi_t^{out}(-n_t)^+\), with zero export credit in the audited custom tariff. |
| Shared service guard | For the specific settled-load fixture, compute non-EV net energy first. The charger then receives at most \([\Delta K^{grid}_t-n_t^{nonEV}]^+\), subject also to its own limits. If non-EV load alone breaches the limit, that fixture rejects the interval. The guard is a conditional edge; it does not certify the native service limiter. |
| Service outcomes | At an active comfort boundary, violation is \((T^{lo}_t-T_t)^+ + (T_t-T^{hi}_t)^+\). Check EV target at the declared departure boundary against the completed session state. Preserve earlier violations when recovery occurs. Feasibility under actual plant conditions is an evaluator judgment with its own evidence. |

The physical assignments follow the bounded [energy audit](../../reports/setup/energy_balance_validation.md),
[clock and reset audit](../../reports/setup/episode_contract_validation.md),
[EV witness](../../reports/setup/ev_tariff_validation.md) and
[grid accounting](../../reports/setup/run_kpi_validation.md). The native
thermal history and battery aging state are latent; an isolated Twin
snapshot contains estimates derived from allowed history.
The audit stores PV as a signed grid contribution, so its column equals
`-g_t`. The P5.2 cross-check recovers all 432 saved meter balances under
this convention and verifies the signs of the matched battery residuals.
The refined graph has 57 nodes, 128 explicit relations and 10 implicit
persistence relations. Structural checks
passed for phase ordering, time lags and forecast-role isolation.

## Prediction, execution and observation

- At issue \(t\), \(F_{t\to s}=f_F(H^{forecast}_{\le t},D_{\le t},s,U^F_t)\)
  for target \(s>t\). \(D\) holds eligible declared plans. The P2 forecaster
  consumes completed measurements and issues persistence or daily-lag
  estimates. Its role-restricted adapter may receive settled PV and load
  measurements that the current diagnostic view lacks. Only the issued
  forecast crosses that role boundary. A bias changes the issued value,
  leaving the realized exogenous series unchanged.
- Reference and Operational predictions use the same eligible snapshot
  and stated hypothetical action where supported. The Reference parameters
  stay frozen. Operational parameters identify an explicit model version.
  An injected approximation change acts only in that predictive
  assignment. A physical fault can also cause prediction error as its
  consequence. The graph treats those two routes as distinct causes of a
  shared symptom. One operational version change is counted once even
  when the old and new parameter values appear in an audit log.
- Construct \(u_t^p\) from the current contract, eligible beliefs, issued
  forecasts and supported conditional predictions. A planning error can
  affect its result. A separate delivery assignment uses the queue and
  delivery status to produce \(u_t^r\). The validator tests deadline,
  version, bounds and authority before \(u_t^x\), including explicitly
  reported fallback. Rejection of stale or missing input is containment.
  A model-only change reaches the plant only through executed decisions.
- For observation channel \(j\), record source boundary, availability
  boundary, unit, value, and provenance. An observation can be missing,
  delayed or noisy through the measurement assignment. The delay queue
  releases only records available at \(t\). Temperature, reported SOC,
  outdoor temperature and net exchange have separate clocks. A missing
  reading is represented by absence, not zero. Raw thermal memory,
  device limits and injected labels stay private.
- Residuals are observed minus predicted, matched by episode, target,
  unit and model/forecast version. Use the observed indoor temperature
  only after its controlled interval settles. PV, fixed load and battery
  terminal-flow residuals need compatible component measurements before
  runtime use. A missing input or prediction produces an explicit
  unavailable result. [Residual audit](../../reports/setup/twin_residual_validation.md)

## Latent states and interventions

| Quantity | Runtime evidence and interpretation |
| --- | --- |
| Indoor physical state and thermal memory | Indoor temperature is available through an eligible channel. Recurrent tensors, unmeasured gains, actual HVAC allocation and true available capacity stay latent. Demand, irradiance and occupancy gaps cause the current Twin to abstain. |
| EV and stationary energy | Reported SOC uses the documented denominator and timing. A conversion to nominal kWh is an estimate. True available capacity, efficiency, clipping and hidden arrival or reset components are separate state. |
| Weather, occupancy, PV and demand | Eligible reported observations and published forecasts are distinct. Future realized weather and load are unavailable. An occupancy plan is a declared intention with provenance. |
| Forecast, model and coordination causes | Issued values, versions and eligible dispatch logs can be observed. Whether an approximation, forecast, or delivery mechanism caused the outcome is inferred. Injection truth is evaluator-only. |
| Unmodeled causes | Disturbance terms can cover incomplete mechanisms. An unresolved or novel cause and abstention are distinct dispositions. No probability or detection threshold is assigned here. |

A benchmark intervention replaces one named assignment or capability
at its scheduled onset. Keep the initial conditions and other exogenous
realizations matched where the fixture permits. Reference/Operational
model-only comparisons keep plant inputs and executed actions matched
when estimating a direct predictive effect. A closed-loop comparison
allows accepted actions to differ and answers a different question.

Numerical fault states carry persistence until changed by the scenario
or supported dynamics. Exogenous disturbances may share causes or be
serially dependent. The default graph asserts neither independent
fault priors nor unconditional observational identifiability. In the
selected simultaneous fixtures, control each intervention separately
and jointly. In the shared-service cascade, thermal feedback can change
later HVAC demand and thereby reduce remaining EV capacity. No second
equipment fault is required. The matched [battery factorial](../../reports/setup/twin_separation_validation.md)
shows a plant loss and matching Twin mismatch can cancel the residual.

Routine rescheduling or delivery retry may change the command assignment
within unchanged constraints. Forecast correction changes the issued
forecast, and approved promotion changes the Operational version. A
resident confirmation changes the contract. These do not directly edit
equipment capability. Any real diagnostic probe still requires the
approved bounded policy and independent validation. Housing dynamics
outside the audited windows, correlated cause priors, quantitative
identifiability and the inference representation remain separate gates.
