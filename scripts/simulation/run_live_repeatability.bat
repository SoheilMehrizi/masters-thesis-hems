@echo off
rem Live-model repeatability (researcher decision 2026-12-03): 2 pilot episodes x 3 repeats per model.
rem About 6 x 36 = 216 calls per model; 6 models. Needs network access to api.gapgpt.ir.
cd /d "%~dp0..\.."
".venv\Scripts\python.exe" -m unittest tests.simulation.test_live_payload tests.simulation.test_jev_endpoint
if errorlevel 1 goto end
for %%M in (gapgpt-qwen-3.6 typesafe/jev-1.14 gpt-6-luna claude-sonnet-5-5 gapgpt-deepseek-v4.1-flash gemini-3.8-flash) do (
  for %%R in (rep1 rep2 rep3) do (
    ".venv\Scripts\python.exe" scripts\simulation\pilot_live_home.py --confirm-live --model %%M --tag %%R --budget 80 --episodes "4344:ev_power,4512:cooling_capacity_035"
  )
)
".venv\Scripts\python.exe" scripts\simulation\summarize_live.py
:end
echo.
echo Finished. Results: reports\setup\live_models_summary.json
pause
