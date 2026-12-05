# P3.4 LA-UPAHEM comparison scope

The researcher approved the supplementary HVAC and stationary-battery
preference-adaptation comparison on 2026-11-24. Its scope is limited to how
controllers adapt to a confirmed comfort preference while managing electricity cost.
LA-UPAHEM does not provide causal fault labels or an equipment diagnosis.

The primary source is Xiao Du, Fengji Luo, Juntao Hu, Wei Zhou and Junhao
Wen, *Adaptive home energy management to self-motivated user preferences
via iterative LLM-augmented reinforcement learning*, Applied Energy 415
(2026), 127976. Sections 5.1–5.4 and Algorithm 1 on PDF pages 5–7 define
the reward/state candidates, SAC training, feedback, search and warm start.
Section 6.1 on PDF page 8 specifies the five-minute simulator, disjoint
training/validation/test days, five rounds, five candidates per round and
90 episodes per candidate. [Paper DOI](https://doi.org/10.1016/j.apenergy.2026.127976)

| Paper mechanism | Proposed Alameda implementation |
| --- | --- |
| Generation, result analysis and search before control | Three provider roles propose reward/state candidates, summarize calibration outcomes and select warm-start and final candidates. The development run supplies scripted replies through the same interface. |
| Generated Python for rewards and state modification | Typed cost and comfort weights and a selected derived feature. Existing code evaluates the specification. |
| SAC and warm-start transfer | Pinned CityLearn SAC, small networks and actor-only warm starts. Critic weights, optimizer state, normalization and replay buffers start fresh. |
| Air conditioning and battery in a five-minute environment | Hourly signed HVAC and stationary-battery commands, with the EV held idle and no EV requirement in this pilot. The band is active throughout each episode. |
| Cost, thermal discomfort and emissions objectives | Cost and comfort only. The confirmed band is scored separately from the training reward. Calibration candidates that meet the band take priority in selection. |
| Isolated training, validation and final evaluation | The frozen fit and calibration allocations begin at rows 240 and 2568. Calibration outcomes drive selection. The reserved test window is unused. |

The actor uses allowlisted observations, the published tariff and one
derived feature. A deterministic command gate checks direction, bounds and
battery headroom. The plant executes the resulting command and the report
counts every comfort violation, including those during warm-up. A
calibration winner that misses the band remains an experimental result.

The matched pilot trained two candidates per round over two rounds for
each of two confirmed bands, 22.5–23.5 °C and 24.5–25.5 °C. It applied the
new band at episode reset to measure offline retraining. The selected
original actor initialized both first-round retraining candidates, and the
winner of each first round initialized the second round. An unchanged
actor and the selected retrained actor faced the same calibration window,
seed, revised contract, and command guard. Actor hashes verify the
transfers and absence of updates during evaluation. Each budget used 14
scripted role calls outside control intervals.

| Fit episodes per candidate | Intervals executed | Original-band misses | Revised band, frozen policy | Revised band, retrained policy |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,224 | 64 of 72 | 72 of 72 | 72 of 72 |
| 4 | 2,952 | 70 of 72 | 72 of 72 | 72 of 72 |

Both revised-band policies recorded 423.71 °C-hours of violation in each
budget. The longer budget repeated the same fit window and seed. The
results verify the mechanism and show no comfort improvement at these
budgets. P3.4 is complete for development. Final comparison still requires
live model runs and a frozen experiment protocol.

Before a live comparison, pilot and freeze the seed set, training budget,
role prompts and model. Record import cost, occupied violation burden, fit
time, inference time and model usage separately.

Repeat the [development validation](../../reports/setup/upahem_development_validation.json)
with `./.venv/Scripts/python.exe scripts/simulation/validate_upahem.py`. Add
`--fit-episodes 4` to repeat the [budget sensitivity run](../../reports/setup/upahem_development_fit4_validation.json).

The revised-band diagnostic replay found both one-episode actors requested
cooling on all 58 controllable spring intervals while the home was below
the band. The direction gate blocked every request. In a separate hybrid
variant, the existing thermostat supplied HVAC commands whenever the
retrained actor had no eligible command outside the band. It reduced
retrained comfort burden from 423.71 to 240.63 °C-hours in spring and from
130.07 to 45.74 °C-hours in summer, with higher import cost in both.
The standalone thermostat recorded 34.85 °C-hours in summer.
The hybrid remains a separate experimental variant.
[Revised-band diagnostic replay](../../reports/setup/upahem_revised_band_fit1_diagnostics.json)

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_upahem.py --diagnose-revised-band
~~~

## Whole-home adapter fix (results audit, 2026-12-05)

In campaign v3 the trained actors issue hourly HVAC and storage commands; the EV follows the shared v1
charging rule. The actor's storage guard ignores the battery capacity-power curve and conversion losses, so
near-full or near-empty requests were a saturating transfer the Twin could not predict. The independent
physical gate then replaced the whole command (HVAC and EV included) by an idle hold in about 8.9 of 18
controlled hours per run. This produced an artificial EV shortfall and inflated comfort violation. The adapter
now drops only the saturating storage part (the paper's environment clips such requests), and all 1,920
LA-UPAHEM runs were re-executed (commit c920cdf). Pre-fix runs are kept in
`outputs/campaign/campaign_v3_la_upahem_pre_fix_20261205/`. Results: notebooks/HEMS_Final_Results.ipynb, IV.3.
