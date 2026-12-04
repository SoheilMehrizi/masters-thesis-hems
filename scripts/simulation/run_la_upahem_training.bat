@echo off
rem LA-UPAHEM actors for the whole-home adapter (Du et al. 2026, Algorithm 1, paper budget:
rem 5 rounds x 5 candidates x 90 episodes, original and revised comfort band, 10 houses).
rem Long CPU job; resumable only per house. Scripted LLM roles (no API calls).
rem Quick check first:  run_la_upahem_training.bat quick
cd /d "%~dp0..\.."
if "%1"=="quick" (
  ".venv\Scripts\python.exe" scripts\simulation\train_la_upahem_home.py --workers 2 --rounds 2 --candidates 2 --episodes 4
) else (
  ".venv\Scripts\python.exe" scripts\simulation\train_la_upahem_home.py --workers 10
)
echo.
echo Finished. Send back: configs\simulation\la_upahem_actors_v1.json
pause
