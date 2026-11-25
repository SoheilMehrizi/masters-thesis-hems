# P3.2 development MPC/MILP formulation

The researcher approved the hourly, cost-minimizing MILP structure for
calibration on 2026-11-23. The thermal coefficients are provisional. The
[agreed component contracts](COMPONENT_CONTRACTS.md) specify the model class,
cost objective, information boundary and independent execution check. This
document records the approved structure and its development pilots.

Each solve starts from current eligible estimates of indoor temperature,
stationary battery energy and EV energy. A versioned input associates each
hourly interval with an issued outdoor temperature, fixed load and PV
forecast, the published tariff, and declared device availability. The active
comfort band is specified at each state boundary using the confirmed contract.
Future EV availability is supplied as a declared plan. A future arrival
requires a declared or estimated arrival SOC, represented as the fixed
initial EV energy of that modeled session. A new session requires a new
arrival state. Future realized plant trajectories and evaluator fault labels
remain outside the inputs.

For each hour, the MILP chooses nonnegative electrical powers for heating
($H$), cooling ($C$), stationary charging ($B^+$) and discharging ($B^-$),
EV charging ($E^+$), grid imports ($I$), and exports ($X$). The power and
state equations below use one-hour steps, so kW times one hour gives kWh.

- Grid balance is $I-X=L-G+H+C+B^+-B^-+E^+$, with fixed load $L$ and PV $G$.
- Predicted indoor temperature is $T_{t+1}=aT_t+(1-a)T^{out}_t+b_hH_t-b_cC_t$.
- Stationary energy is $B_{t+1}=B_t+\eta_c B_t^+-B_t^-/\eta_d$.
- EV energy is $E_{t+1}=E_t+\eta_e E_t^+$.

Binary mode variables prevent simultaneous heating and cooling, stationary
charging and discharging, or grid import and export. Power limits, energy
limits, the active comfort band and the EV deadline target are hard
constraints. The objective minimizes hourly import charges less explicit
export credits. Unspecified export credit is zero, as in the synthetic
tariff. The prototype uses cost as its supported soft objective.

Each solve covers the confirmed EV deadline if one is pending. When the
provided horizon ends before it, the solver returns `needs_lookahead`.
Declared disconnected hours constrain charging to zero. The solver reports
an existing hard violation at the current boundary, along with whether the
model can meet the remaining active bounds when enough information is
available. That assessment is separate from an executable schedule. The prototype
uses a zero-command fallback with an explicit reason in these cases and on
solver or validation failure. Zero commands satisfy the command bounds. Actual
comfort, deadline and grid outcomes remain separately measurable. The
fallback neither changes the contract nor certifies recovery.

The independent validator recalculates power balance, state transitions,
objective, authority, comfort, deadline and device bounds from the proposed
dispatch. It rejects stale inputs and applies only the first validated
interval. The runtime pilot then observes the next state, builds a fresh
request and solves again. The solver uses SciPy 1.17.1 with HiGHS and a
five-second development limit. The timeout policy discards an unproven
incumbent. Numerical comparison tolerance is $10^{-6}$ for the dispatch
checks, independent of simulator prediction error.

The development thermal parameters are $a=0.92$ and
$b_h=b_c=1.0$ °C/kWh. The stationary battery uses 0.94 charge and discharge
efficiencies. The EV uses 0.85 combined efficiency. These are provisional
constants. Nominal power and energy limits come from P1. The reduced model
omits standby loss, aging, HVAC mode restrictions beyond the supplied
availability flag, and terminal stored-energy valuation. It assumes a
grid-connected home. Before final comparison, audit the model and
coefficients, horizon policy, and fallback under the approved information
boundary, and freeze them before any held-out use.

Eleven checks passed, including known optima for heating, cooling and tariff
dispatch, stale-plan rejection, nonfinite-state rejection and hard constraint failures. An EV-only
nominal winter pilot replanned 14 times using the current measured state, a
declared connected session and persistence forecasts. The full 32-interval
run replayed exactly. SOC reached 81.06% against an 80% target.

A separate nominal winter pilot executed the first validated heating and
battery command. It used completed measurements and a stated zero-PV
assumption for the second forecast hour. The model predicted 23.34 °C inside
the confirmed test band of 22.5–23.5 °C. CityLearn reached 24.14 °C, which
exceeded the upper bound by 0.64 °C. Predicted and measured battery energy
after the interval were 0.608 and 0.604 kWh.

The [development evidence](../../reports/setup/mpc_development_validation.json)
records analytic cases, simulator actions and prediction errors. Repeat with
`./.venv/Scripts/python.exe scripts/simulation/validate_mpc.py`.

The thermal calibration used the approved winter fit window starting at row
240 and audited the candidates in the separate spring calibration window
starting at row 2568. Each window had ten 72-interval fixed-command runs
across the two assigned seeds. Four sets of matched short runs per window
compared idle, heating and cooling from identical warm-up states. The
reserved test window was unused. The plant and controller code were
unchanged.

| Thermal model | Spring one-hour MAE | Spring six-hour MAE | Observed comfort misses among one-hour predictions inside 22.5–23.5 °C |
| --- | ---: | ---: | ---: |
| Provisional coefficients | 1.41 °C | 6.85 °C | 40 of 54 |
| Constrained trajectory fit | 0.47 °C | 1.79 °C | 22 of 68 |
| Matched-response fit | 3.18 °C | 16.51 °C | 64 of 74 |

The trajectory fit reduced average error but drove the cooling coefficient
to its numerical lower bound. Matched spring runs measured cooling effects
from 2.82 to 6.82 °C per kWh at the first controlled interval. Fitting those
short responses on winter data preserved cooling but increased error over
longer trajectories. Neither candidate was adopted. The approved MILP and
its execution checks are complete for development. Final comparative HVAC
runs require a thermal model with validated comfort predictions, including a
check against Twin predictions when that service is available.

The [calibration receipt](../../reports/setup/mpc_thermal_calibration.json)
records the models, split digest, sample hashes and errors. Repeat with
`./.venv/Scripts/python.exe scripts/simulation/calibrate_mpc.py`.

A follow-up fitted a separate temperature model with one prior indoor
temperature and daily clock terms. It used winter matched-response gains
for heating and cooling and held outdoor temperature constant over each
forecast horizon. Fit parameters were carried to the spring calibration
and summer development windows. The additional history reduced six-hour
error relative to the provisional model, but spring one-hour MAE rose from
1.39 to 1.74 °C. The candidate predicted in-band temperatures when the
simulator remained outside on 26 of 38 one-hour spring predictions.
On the same rows, the earlier trajectory fit had 0.41 °C one-hour MAE and
22 false in-band predictions out of 68. It also had lower six-hour MAE
in both comparison windows.
Comfort certification and promotion remain unsupported.
[Public-history pilot](../../reports/setup/contextual_thermal_pilot.json)

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/pilot_contextual_thermal.py
~~~

The settled-signal pilot evaluated simulator proxies for prior-interval
direct and diffuse irradiance (W/m²), occupant count, and separate
heating and cooling electricity (kWh). The experiment captured them at
the next decision boundary. Future irradiance and occupancy were held at
the last available reading, and planned power was used in place of
future HVAC measurements. These are candidate sensor signals in an
offline experiment. They have no production observation mapping yet.

| Evaluation window | One-hour MAE, public history → with proxies | Six-hour MAE, public history → with proxies | False in-band among one-hour predictions reported in-band, with proxies |
| --- | ---: | ---: | ---: |
| Spring calibration | 1.04 → 0.48 °C | 2.72 → 2.07 °C | 26 / 62 |
| Summer development | 1.35 → 0.65 °C | 2.67 → 2.65 °C | 8 / 24 |

The proxies improved the matched public-history model. The earlier
trajectory fit still had lower one-hour error on these windows, so the
pilot supports further sensor evaluation while comfort certification
remains open. The held-out test allocation was unused.
[Settled-signal pilot receipt](../../reports/setup/settled_hvac_pilot.json)

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/pilot_settled_hvac.py
~~~
