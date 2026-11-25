# P3.3 constrained direct LLM scheduling

The model receives the same typed state, forecast, availability, nominal
device parameters, and confirmed requirements used by the P3.2 optimizer.
It returns one JSON schedule of electrical device powers. The model directly
chooses the powers. The runtime recalculates grid flows, state predictions
and cost, then uses the same deterministic constraint validator as P3.2.
No optimizer produces or repairs the candidate.

The validator checks the request identity, schedule order and completeness,
device authority, power bounds and modes, the active comfort bands, energy
bounds and the EV target at its deadline. Only the first validated interval
can be executed. The simulator checks live EV connection and action-space
bounds before it takes the command. After the interval, a new request uses
the current state. Invalid proposals, model abstention, provider failures
and known request conflicts produce the same zero-command fallback and an
explicit reason. Model abstention does not establish infeasibility.

This is the direct scheduling comparison for P8.7. It uses the provisional
P3.2 prediction model, so a validated model prediction alone does not
establish real simulator comfort compliance. Model selection and inference
budgets remain development decisions until the final comparison is frozen.

Run the offline check from the repository root.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py
~~~

The check exercises the request protocol, rejection cases, adapter and
an EV-only CityLearn fixture with a scripted provider. The model endpoint
is not contacted by the offline check. [Offline evidence](../../reports/setup/direct_llm_development_validation.json)

For one synthetic live request, set HEMS_LLM_BASE_URL and HEMS_LLM_MODEL
in the process environment. The adapter accepts a base URL with its version
prefix or the full endpoint URL. Set HEMS_LLM_PROTOCOL to responses for a
Responses API endpoint. The default is Chat Completions. If required
by the endpoint, set HEMS_LLM_API_KEY as an environment secret. The key is
sent only as the authorization header. It is excluded from the prompt and
the saved receipt.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live
~~~

The live smoke test sends one synthetic two-interval request and records
the model ID, provider latency, token counts when supplied, and validation
outcome in reports/setup/direct_llm_live_smoke.json. It executes no device
command. Closed-loop evaluation with a live model is a separate step.

The [first live receipt](../../reports/setup/direct_llm_live_smoke_prompt_v1.json)
confirmed connectivity and authentication. The gateway reported
qwen3.6-35b-a3b and the model abstained on a feasible request. The second
prompt revision clarifies the terminal deadline, disabled devices and
feasibility priority. The validation equations and bounds are unchanged.
The [second live receipt](../../reports/setup/direct_llm_live_smoke.json)
passed independent validation. It scheduled 5 kW in the cheaper hour and
0 kW in the second hour, reaching the modeled target of 15 kWh at the
deadline. Both live requests used synthetic inputs. P3.3 is complete for
development, with live closed-loop comparison reserved for P8.7.

The GapGPT preset uses the Responses API at `https://api.gapgpt.ir/v1`
with the selected model gapgpt-qwen-3.6. Run the following in an interactive
PowerShell terminal to enter a key without displaying it or saving it in
command history. The command omits the DeepSeek-specific settings in the
example so the Qwen model uses the gateway defaults.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live --gapgpt --prompt-key
~~~

To check a joint HVAC and EV request, add `--mixed-hvac-ev`. The synthetic
home needs heating in the first interval to stay inside the comfort band,
as well as charging before the deadline. It uses the same provisional
thermal equations and independent plan validator. It sends one request
and applies no device command. Its separate receipt is
`reports/setup/direct_llm_live_hvac_ev_smoke.json`. The offline check
rejects an EV-only reply and accepts a feasible joint schedule.

The first mixed live run reached Qwen and returned an EV schedule with
zero heating. The validator rejected the predicted 22.2 °C against a
22.5 °C lower bound. Prompt v3 includes the first interval's passive
temperature and ending comfort band and instructs the model to check
every interval. [Rejected v2 receipt](../../reports/setup/direct_llm_live_hvac_ev_smoke_v2.json)

The follow-up live run using the project-local key passed. The validator
computed 22.50 °C after the first interval, 22.54 °C at the second boundary,
and 17.5 kWh at the EV deadline against a 15 kWh minimum. This is a feasible
synthetic proposal. [Accepted mixed receipt](../../reports/setup/direct_llm_live_hvac_ev_smoke.json)

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live --gapgpt --mixed-hvac-ev --prompt-key
~~~

For persistent GapGPT access, put `HEMS_LLM_API_KEY=your_key` in the
project-root `.env` file. The [template](../../.env.example) lists the
variable name. Git ignores the local file. The nonsecret endpoint,
model and protocol are tracked in the
[GapGPT configuration](../../configs/simulation/gapgpt_model.json).
The runner reads the local credential on every invocation and passes it
to the HTTP adapter. The optional hidden prompt overrides the file for
one run. Custom endpoints invoked without `--gapgpt` retain their process
environment configuration.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live --gapgpt --mixed-hvac-ev
~~~
