# HEMS project user manual

Use the local dashboard to run, compare and export fixed-action CityLearn experiments, inspect causal graph metadata and replay scripted coordination. Use the scripts below to reproduce the benchmark, controller, Twin and diagnosis studies. The project currently runs a simulated home. The full agent workflow and final comparisons are listed in the [remaining tasks](REMAINING_TASKS.md).

## Dashboard specifications

| Requirement | Local dashboard |
| --- | --- |
| Operating environment | Windows PowerShell and a browser on the same computer |
| Runtime | Project Python 3.11 environment and pinned CityLearn 3.2.0 checkout |
| Inputs | Recovered Custom Alameda data. The optional frozen thermal scenario uses its separate recovered schema and weights. |
| Packages | [Simulator lock](../environments/simulation/requirements.lock) and [UI lock](../environments/simulation/requirements-ui.lock) |
| Address | Loopback `127.0.0.1`, default port `8501`. The report preview uses port `8768`. |
| Results | Writable `outputs/experiments/` for saved JSON, CSV and native exports |
| Model credential | Optional live model command only. Offline simulation, graph and scripted replay use no key. |

The local dashboard uses Streamlit. The React, FastAPI and PostgreSQL
development lab has separate startup requirements below. Minimum hardware capacity
for a full experiment campaign has not been benchmarked.

### React experiment lab

Use the React lab to queue the verified EV fixture and inspect its
persisted result in English or Persian. It uses pinned Python, Node and
PostgreSQL images through Docker Compose. One worker processes isolated
CityLearn copies. Cancellation invalidates the active attempt's
right to publish. An already-running isolated simulator may finish cleanup.
Expired worker attempts can be reclaimed, with only the current attempt
allowed to publish a result.

#### Start with Docker Compose

1. Start Docker Desktop with Linux containers and Compose enabled. Verify
   that `vendor/CityLearn/citylearn` and `data/recovered/PACKAGE_MANIFEST.json`
   exist. The worker mounts both inputs read-only. Initial builds download
   the locked dependencies and a CPU-only PyTorch wheel.
2. Create three separate private files from PowerShell in the repository root:

   ~~~powershell
   $env:HEMS_PLATFORM_SECRET_DIR = Join-Path $PWD '.build-tmp/platform-secrets'
   New-Item -ItemType Directory -Path $env:HEMS_PLATFORM_SECRET_DIR -Force | Out-Null
   foreach ($name in @('database_password', 'runtime_password', 'access_token')) {
       $path = Join-Path $env:HEMS_PLATFORM_SECRET_DIR $name
       if (-not (Test-Path -LiteralPath $path)) {
           [IO.File]::WriteAllText($path, [Guid]::NewGuid().ToString('N'))
       }
   }
   docker compose -f environments/platform/compose.yml up --build -d --wait
   ~~~

3. Open the lab and use the contents of `access_token` as the runtime
   access token. The default port is 8510. To use another port, set
   `HEMS_PLATFORM_PORT` before startup. [React lab](http://127.0.0.1:8510/dashboard/)
4. To enable live Qwen for the containerized lab, put the key alone in a
   fourth file named `qwen_key` in the same private directory, then run
   `docker compose -f environments/platform/compose.yml -f environments/platform/compose.qwen.yml up --build -d --wait`.
   The host launcher reads `HEMS_LLM_API_KEY` from the repository's ignored
   `.env` file.
5. Stop the stack with `docker compose -f environments/platform/compose.yml stop`.
   The named volumes retain runs and workflow checkpoints. Use the same
   Compose files and secret directory when restarting.

#### Run an experiment

1. Select a topology, workflow variant, decision provider and test condition.
   Keep **Scripted** for an offline comparison. **GapGPT Qwen** uses the
   backend profile and may make paid calls. The connection check sends one
   synthetic request. Incoming live responses still pass the decision
   contract and independent dispatch validation.
2. Leave the optional request empty for the default 0.5 kWh goal, or enter
   `add 0.6 kWh` or `افزایش شارژ خودرو ۰٫۶ کیلووات‌ساعت`. Interpret the
   request, edit the draft if needed and confirm it for simulation step 18.
   A gain below 0.5 kWh requires separate consent.
3. Queue the experiment. If you enabled the approval pause, select
   **Approve isolated simulation** after the job reaches **awaiting approval**.
4. Read the observed outcome, then expand **House and Twin**, workflow
   decisions and **Validation and dispatch** to inspect the evidence and
   settled CityLearn observation. Missing readings are labeled unavailable.
5. Export the run JSON or reload it by its saved ID. The comparison panel
   counts matching scripted runs for the default fixture and call budget,
   including failed, cancelled and pending jobs.

#### Start with the Windows host worker

1. Install the optional API packages outside the simulator environment:

   ~~~powershell
   $env:UV_CACHE_DIR = Join-Path $PWD '.uv-cache'
   .\.tools\bin\uv.exe pip install --python .venv/Scripts/python.exe --target .build-tmp/platform-deps -r environments/platform/requirements.lock
   .\.tools\bin\uv.exe pip install --python .venv/Scripts/python.exe --target .build-tmp/platform-graph -r environments/platform/requirements-graph.lock
   $env:PYTHONPATH = (Resolve-Path '.build-tmp/platform-deps').Path
   ~~~

2. Build the dashboard with Node and npm. The checked lockfile pins React
   and the build tool. On this host the cached Node container can supply
   npm if it is unavailable in PowerShell. Mount only `platform/web`
   when using that option.

   ~~~powershell
   Push-Location platform/web
   npm ci --include=dev
   npm run build
   Pop-Location
   ~~~

3. Start Docker and set `HEMS_PLATFORM_DB_PASSWORD` to a private password
   for the local database. Start the database with the pinned image.
   Port `55432` is the default. On a new host Docker needs access to the
   pinned image digest.

   ~~~powershell
   docker compose -f environments/platform/compose.database.yml up -d --wait
   ~~~

4. Set `HEMS_PLATFORM_ADMIN_DSN` to the local administrator connection
   string, using database `hems` and port `55432`. Set
   `HEMS_PLATFORM_RUNTIME_PASSWORD` to a separate private password of
   24 characters or more. Provision the schema and restricted
   `hems_runtime_worker` role:

   ~~~powershell
   .\.venv\Scripts\python.exe -m hems_sim.platform.provision
   ~~~

5. Set `HEMS_PLATFORM_DSN` to the worker connection string and
   `HEMS_PLATFORM_TOKEN` to a separate private ASCII token of at least
   24 characters. Use the runtime role rather than the database
   administrator for normal runs. The access token is separate from your
   Qwen key. Start the worker and API together:

   ~~~powershell
   powershell -ExecutionPolicy Bypass -File scripts/ui/start_platform.ps1
   ~~~

6. Open [React lab](http://127.0.0.1:8510/dashboard/), paste the runtime
   token, choose a topology and condition, and queue the experiment.
   Expand the workflow events and the public causal graph. **Export run
   JSON** downloads the immutable manifest and results. Keep the run ID
   to reopen it via **Load saved run** after refreshing the page. Use
   **فارسی** to switch to the right-to-left layout.

Stop the API and worker with **Ctrl+C** in the launcher window. To stop
the database while retaining its data, run
`docker compose -f environments/platform/compose.database.yml stop`.
The development launcher runs the API and worker on the Windows host.
The database is the only service managed by this Compose file.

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

If port 8501 is occupied, add `-Port 8502` to the command and open
[port 8502](http://127.0.0.1:8502). Press **Ctrl+C** in the launcher window
to stop the local server.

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

## 3. Inspect the graph and replay coordination

1. Expand **Causal graph metadata** to see variables, units, timing,
   access classes and the mechanism for each edge. Use the evidence
   reference and uncertainty field to check whether a mechanism was
   supported in the development fixtures.
2. Expand **Coordination replay**. Select **hierarchical** and test
   condition **none**, then choose **Replay coordination**. The fixed
   fixture proposes EV charging and passes it to the independent validator.
3. Compare **centralized**, **hierarchical** and **decentralized** on the
   same snapshot. The trace records D1 routing, D2 diagnostic tool
   selection and D5 intervention choice. In the decentralized replay,
   select **disagree** to exercise fallback.
4. Try **timeout**, **malformed** and **revoked**. Review the outcome and
   use **Download coordination trace** to save the JSON. A validated
   proposal contains normalized commands. No device commands are sent
   by this replay and the observed recovery field stays empty.

Use the fixed-action simulator controls to execute and export actual
CityLearn runs. The replay uses scripted providers, so its elapsed
times and usage fields do not measure live model performance.

### Run the validated EV simulator workflow

1. Expand **Validated EV simulator workflow** and select a topology.
2. Choose **none** and click **Run validated EV workflow**. The runner
   resets its own CityLearn copy, confirms the fixed EV fixture at hour
   17, validates one charging action, and checks the observation at hour
   18. It does not use a live model or command a physical device.
3. Compare **CityLearn observation** with **Optimizer prediction**.
   The trace separately records the Thermal Twin prediction statuses
   and missing inputs. It reports verification of this fixture's EV
   obligation, rather than claiming episode-wide recovery.
4. Try **revoked**, **no_delivery**, or **diagnostic_abstention**
   to see how rejected authority, uncertain delivery, and missing
   diagnosis evidence affect dispatch. **Download simulator workflow
   trace** saves the result, including failure reasons.

## 4. Reproduce the development studies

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

## 5. Run the optional live Qwen smoke test

Set `HEMS_LLM_API_KEY` in the Git-ignored `.env` at the repository root. Use [.env.example](../.env.example) as the template. The tracked [GapGPT settings](../configs/simulation/gapgpt_model.json) select `gapgpt-qwen-3.6` and `https://api.gapgpt.ir/v1`. The runner reads the local key on each invocation.

~~~powershell
.\.venv\Scripts\python.exe scripts/simulation/validate_direct_llm.py --live --gapgpt --mixed-hvac-ev
~~~

This sends one synthetic HVAC and EV request and applies no device commands. The [receipt](../reports/setup/direct_llm_live_hvac_ev_smoke.json) records the model, proposed actions, independent validation and fallback reason. Treat a pass as evidence that the request and validation path works. Final live comparison also requires frozen budgets, validated thermal predictions and observed closed-loop outcomes.

## 6. Follow the experiment workflow

1. **Specify the question.** Choose a primary outcome and comparable methods. Define the confirmed requirements, independent witness, handover state and outcome window.
2. **Assign the split.** Fit on the approved winter group, calibrate on spring and iterate on development summer. Keep autumn reserved. Use the [frozen development roster](../reports/setup/benchmark_split_review.md) for row boundaries and repeated seeds.
3. **Check eligibility and run.** Verify observability, active contract and device limits. Give competing methods the same timed data. Keep raw evaluator truth private and record the effective configuration and model or Twin version.
4. **Verify realized results.** Score physical runs against the original confirmed contract and its deadlines. Distinguish plan acceptance from recovery in the plant. Retain rejected actions, solver/model failures, incomplete observations and unsupported cases. Report confidence and abstention separately when applicable.
5. **Freeze before final evaluation.** Lock the scenario roster, budgets, stopping rules, models, metrics and paired statistical procedure. Complete the HVAC validation and full workflow gates before running the final comparisons. [Experiment protocol](../docs/research/METRICS_PROTOCOL.md) · [Acceptance criteria](REMAINING_TASKS.md)

## 7. Open the project report

~~~powershell
powershell -ExecutionPolicy Bypass -File agent/scripts/preview/serve_literature.ps1
~~~

Open the [experiment workflow on the report landing](http://127.0.0.1:8768/site/index.html#experiments). Use the language control to switch between English and Persian. The report page links to the manual, locally runnable dashboard and evidence. The report and simulator dashboard use separate local servers.
