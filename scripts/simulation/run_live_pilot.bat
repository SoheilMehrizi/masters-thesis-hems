@echo off
rem Live GapGPT closed-loop pilot v2 (spends up to 230 model calls). Run from File Explorer or a terminal.
cd /d "%~dp0..\.."
".venv\Scripts\python.exe" -m unittest tests.simulation.test_causal_changes.RankingAndReplyRegressionTest tests.simulation.test_live_payload
if errorlevel 1 goto end
".venv\Scripts\python.exe" scripts\simulation\pilot_live_home.py --confirm-live
:end
echo.
echo Finished. Receipt: reports\setup\live_home_pilot_v2.json
pause
