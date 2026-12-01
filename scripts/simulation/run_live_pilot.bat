@echo off
rem Live GapGPT closed-loop pilot (spends up to 200 model calls). Run from File Explorer or a terminal.
cd /d "%~dp0..\.."
".venv\Scripts\python.exe" -m unittest tests.simulation.test_causal_changes.RankingAndReplyRegressionTest
if errorlevel 1 goto end
".venv\Scripts\python.exe" scripts\simulation\pilot_live_home.py --confirm-live
:end
echo.
echo Finished. Receipt: reports\setup\live_home_pilot.json
pause
