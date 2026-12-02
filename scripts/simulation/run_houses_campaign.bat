@echo off
rem Multi-building development campaign (houses study, scripted model, no API calls).
rem 33,264 runs on the 9 new development houses; resumable: rerun to continue after a stop.
rem Optional argument: number of worker processes (default: CPU cores minus 1).
cd /d "%~dp0..\.."
set WORKERS=%1
if "%WORKERS%"=="" set /a WORKERS=%NUMBER_OF_PROCESSORS%-1
if %WORKERS% LSS 1 set WORKERS=1
echo Using %WORKERS% workers
".venv\Scripts\python.exe" -m unittest tests.simulation.test_buildings
if errorlevel 1 goto end
".venv\Scripts\python.exe" scripts\simulation\run_campaign.py --plan v2 --studies houses --workers %WORKERS%
if errorlevel 1 goto end
".venv\Scripts\python.exe" scripts\simulation\pack_campaign.py outputs\campaign\campaign_v2 reports\experiments\houses_runs.jsonl.gz --study houses
:end
echo.
echo Finished. Send back: reports\experiments\houses_runs.jsonl.gz
pause
