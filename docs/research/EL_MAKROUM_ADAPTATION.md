# P3.5 El Makroum agentic scheduling comparison

On 2026-11-24 the researcher approved this supplementary EV-only comparison.
P3.5 is complete for development.
It tests an orchestrator, a deterministic price-window tool and an EV
specialist on a shared scheduling task.

Reda El Makroum, Sebastian Zwickl-Bernhard and Lukas Kranzl, *Agentic AI
home energy management system: A large language model framework for
residential load scheduling*, Results in Engineering 29 (2026), 109857,
describe three appliance specialists, a ReAct orchestrator and MILP
benchmarking. The authors' released implementation and EV prompt describe
15-minute tariffs, calendar deadlines and continuous charging windows.
[Paper](https://doi.org/10.1016/j.rineng.2026.109857) ·
[Author repository](https://github.com/RedaElMakroum/agentic-ai-hems) ·
[EV specialist](https://github.com/RedaElMakroum/agentic-ai-hems/blob/main/ev_charger_agent.md)

| Source mechanism | Proposed Alameda adaptation |
| --- | --- |
| Orchestrator reads tariff and calendar, delegates, schedules and finishes | Bounded structured calls use issued hourly tariff rows and a confirmed departure/SOC contract. The independent validator checks the commit before the orchestrator finishes. |
| Specialist ranks continuous fixed-duration price windows | Enumerate only windows within declared connection and deadline. Duration derives from measured energy and the confirmed target. Full power is used except for a fractional final hour. The specialist selects an enumerated start. |
| Appliance schedule dispatch | Commit one hourly window and revalidate the remaining schedule against the latest EV state before each action. CityLearn checks live charger connection at the execution gate. |
| Austrian day-ahead prices and original appliance data | Use the synthetic Alameda tariff and audited 7.2 kW charger. The window tool ranks gross EV tariff charges. The validator separately recalculates net household import cost. |
| Washing machine, dishwasher and EV comparison against MILP | Use the modeled EV and the common P3.2/P3.3 request and validator. No physical appliances, calendar service, original models, code or datasets are imported. |

The structured sequence preserves tool use and delegation while constraining
the allowable action order. This changes the token and latency comparison.
The continuous-window restriction also limits the candidate space relative
to the shared MILP. Record model choice, prompts, call counts, wall time
and token usage for the live comparison.

Fourteen offline checks passed, including rejection of a cheaper slot
beyond the deadline, insufficient contiguous time, lost availability,
stale preference commitments and premature commit. In the 32-interval nominal winter CityLearn run, a
scripted provider made one commitment through five orchestrator calls and
one EV specialist call. It passed revalidation over 14 controlled
intervals. Actual departure SOC was 81.83% against 80%. This verifies
development execution on the shared EV fixture. Live-model and
multi-appliance performance remain distinct questions.

Repeat the [validation](../../reports/setup/makroum_development_validation.json)
with `./.venv/Scripts/python.exe scripts/simulation/validate_makroum.py`.
