# HEMS project user manual

Use the local dashboard to run, compare and export fixed-action CityLearn experiments. Use the scripts below to reproduce the benchmark, controller, Twin and diagnosis studies. The project currently runs a simulated home. The full agent workflow and final comparisons are listed in the [remaining tasks](REMAINING_TASKS.md).

## 1. Prepare the project

Open PowerShell in the repository root. An existing setup needs the project `.venv`, the pinned CityLearn checkout and the recovered Custom Alameda data. Check those first.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_setup.py
~~~

If the checkout is new, place the supplied archive at `exports/custom_alameda_complete.zip` and run the setup script. First-time installation needs network access. Use the pinned setup to preserve the simulator and recovered artifacts. [Setup and troubleshooting](../README.md)

~~~powershell
powershell -ExecutionPolicy Bypass -File scripts/setup/setup.ps1
~~~

## 2. Run your first dashboard experiment

If Streamlit is missing, install the locked UI dependencies into the project environment.

~~~powershell
$env:UV_CACHE_DIR = Join-Path $PWD '.uv-cache'
.\.tools\bin\uv.exe pip install --python .venv/Scripts/python.exe -r environments/simulation/requirements-ui.lock
~~~

Start the dashboard and open [HEMS Simulator](http://127.0.0.1:8501). Leave the launcher running while you work.

~~~powershell
powershell -ExecutionPolicy Bypass -File scripts/ui/start_dashboard.ps1
~~~

1. In **New experiment**, choose **Custom Alameda**.
2. Set **Start simulation hour** to **0**, **Transitions (hours)** to **48**, **Random seed** to **2022**, and **HVAC action** to **0.20**. Click **Run experiment** and wait for the save confirmation.
3. Under **Saved experiment**, select the run. Choose an observation under **Signal** and inspect **Temperature and set points**. The first 14 transitions warm up the thermal model. The chart places an observation at the boundary after the recorded control interval.
4. Run a second experiment with **HVAC action** set to **0.00**. Keep the scenario, start, duration and seed identical. Use **Compare with** to overlay the first run. A positive HVAC action requests heating and a negative value requests cooling. Battery and EV commands stay at zero in this interface.
5. Download the observations CSV, complete run JSON or standalone interactive chart. Each execution gets a unique directory under `outputs/experiments/`. The JSON includes the run configuration, action and observation records, and native export path. For CityLearn KPIs, use **Open CityLearn results viewer** and select the export folder shown in the dashboard.

The dashboard uses hourly simulation indices. Keep runs within the data year and compare the same observation and interval window. The frozen thermal scenario is a sizing reference with its own schema. Short fixed-action runs illustrate simulator response. Use the controller experiments below for evidence about scheduling and recovery.

If you prefer the command line, the corresponding bounded run with native CSV exports is:

~~~powershell
.\.venv\Scripts\python.exe scripts/ui/export_ui.py --start 0 --steps 48 --hvac 0.2
~~~

## 3. Reproduce the development studies

Run these from the repository root. Many validators replace their named receipt each time. Preserve a copy and the matching configuration when comparing successive revisions.

| Study | Script to run with the project Python executable | Where to read the result |
| --- | --- | --- |
| Full development benchmark replay, including faults, timing, splits and scoring | `scripts/simulation/replay_benchmark_development.py` | [Development manifest](../reports/setup/benchmark_development_manifest.json) |
| Build and verify the local evaluator package after replay | `scripts/simulation/package_development_benchmark.py` | [Package receipt](../reports/setup/benchmark_package_validation.json) |
| Compare controllers in matched healthy EV fixtures | `scripts/simulation/evaluate_healthy_baselines.py` | [Healthy-operation evidence](../reports/setup/healthy_baseline_evaluation.md) |
| Compare rule-based comfort and adapted SAC in matched thermal fixtures | `scripts/simulation/evaluate_healthy_thermal.py` | [Thermal run results](../reports/setup/healthy_thermal_evaluation.json) |
| Check Twin residuals and equipment-versus-model separation | `scripts/simulation/validate_twin_residuals.py`, then `scripts/simulation/validate_twin_separation.py` | [Residuals](../reports/setup/twin_residual_validation.json) and [separation](../reports/setup/twin_separation_validation.md) |
| Validate the joint diagnostic inference path | `scripts/simulation/validate_joint_filter.py`, then `scripts/simulation/validate_dependent_inference.py` | [Filter checks](../reports/setup/joint_filter_validation.json) and [joint evidence](../reports/setup/dependent_inference_validation.json) |
| Validate direct scheduling without a model call | `scripts/simulation/validate_direct_llm.py` | [Offline check receipt](../reports/setup/direct_llm_development_validation.json) |

Record the scenario, split, method, seed, command and output path. Read the status and reasons for rejects, abstentions and failures before comparing headline metrics. The adapted controller workflows in the matched development studies use scripted replies. Twin and diagnosis checks mix simulator-backed fixtures with deliberately synthetic inputs where labeled.

## 4. Run the optional live Qwen smoke test

Set `HEMS_LLM_API_KEY` in the Git-ignored `.env` at the repository root. Use [.env.example](../.env.example) as the template. The tracked [GapGPT settings](../configs/simulation/gapgpt_model.json) select `gapgpt-qwen-3.6` and `https://api.gapgpt.ir/v1`. The runner reads the local key on each invocation.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live --gapgpt --mixed-hvac-ev
~~~

This sends one synthetic HVAC and EV request and applies no device commands. The [receipt](../reports/setup/direct_llm_live_hvac_ev_smoke.json) records the model, proposed actions, independent validation and fallback reason. Treat a pass as evidence that the request and validation path works. Final live comparison also requires frozen budgets, validated thermal predictions and observed closed-loop outcomes.

## 5. Follow the experiment workflow

1. **Specify the question.** Choose a primary outcome and comparable methods. Define the confirmed requirements, independent witness, handover state and outcome window.
2. **Assign the split.** Fit on the approved winter group, calibrate on spring and iterate on development summer. Keep autumn reserved. Use the [frozen development roster](../reports/setup/benchmark_split_review.md) for row boundaries and repeated seeds.
3. **Check eligibility and run.** Verify observability, active contract and device limits. Give competing methods the same timed data. Keep raw evaluator truth private and record the effective configuration and model or Twin version.
4. **Verify realized results.** Score physical runs against the original confirmed contract and its deadlines. Distinguish plan acceptance from recovery in the plant. Retain rejected actions, solver/model failures, incomplete observations and unsupported cases. Report confidence and abstention separately when applicable.
5. **Freeze before final evaluation.** Lock the scenario roster, budgets, stopping rules, models, metrics and paired statistical procedure. Complete the HVAC validation and full workflow gates before running the final comparisons. [Experiment protocol](../docs/research/METRICS_PROTOCOL.md) · [Acceptance criteria](REMAINING_TASKS.md)

## 6. Open the project report

~~~powershell
powershell -ExecutionPolicy Bypass -File agent/scripts/preview/serve_literature.ps1
~~~

Open the [experiment workflow on the report landing](http://127.0.0.1:8768/site/index.html#experiments). Use the language control to switch between English and Persian. The report page links to the manual, locally runnable dashboard and evidence. The report and simulator dashboard use separate local servers.
