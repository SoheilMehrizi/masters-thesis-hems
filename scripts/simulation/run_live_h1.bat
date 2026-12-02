@echo off
rem Live-LLM replication of H1 on the approved handover cohort: full vs diagnosis-free, same live model.
rem Usage: run_live_h1.bat MODEL [EPISODES]   e.g.  run_live_h1.bat gpt-6-luna 40
rem About 15-25 calls per run, 2 runs per episode. Resumable: rerun to continue.
cd /d "%~dp0..\.."
if "%~1"=="" (echo Give a model ID, e.g. run_live_h1.bat gpt-6-luna 40 & goto end)
set EPISODES=%~2
if "%EPISODES%"=="" set EPISODES=40
".venv\Scripts\python.exe" -m unittest tests.simulation.test_live_payload tests.simulation.test_handover_cohort
if errorlevel 1 goto end
".venv\Scripts\python.exe" scripts\simulation\run_live_h1.py --confirm-live --model %~1 --episodes %EPISODES%
:end
echo.
echo Finished. Receipt: reports\setup\live_h1_*.json
pause
