@echo off
rem Audit fixes and Parts 1-2 of 2026-12-04, in dependency order. No API calls, no held-out data.
rem   1. full test suite (stops on failure)
rem   2. plant-Twin thermal mismatch, selected on FIT windows        (~1,100 short runs)
rem   3. reference-paper diagnosers (DBN, EECL, Agentic FDD), fitted on FIT, selected on CALIBRATION (~1,900 runs)
rem   4. neutral fixed-time handover cohort v3, clean + realistic    (~5,400 short runs)
rem LA-UPAHEM actor training is separate and long: scripts\simulation\run_la_upahem_training.bat
rem Optional argument: worker processes (default: cores minus 1).
cd /d "%~dp0..\.."
set WORKERS=%1
if "%WORKERS%"=="" set /a WORKERS=%NUMBER_OF_PROCESSORS%-1
if %WORKERS% LSS 1 set WORKERS=1
echo Using %WORKERS% workers
rem tests\ is not a package, so discovery must not pass "-t ." (it crashed with ImportError on 2026-12-04).
".venv\Scripts\python.exe" -m unittest discover -s tests > reports\setup\tests_20261204.txt 2>&1
type reports\setup\tests_20261204.txt | findstr /R "^Ran ^OK ^FAILED"
rem Continue only on an explicit OK line: a failure or a discovery crash both stop here.
findstr /R "^OK" reports\setup\tests_20261204.txt >nul || goto end
".venv\Scripts\python.exe" scripts\simulation\calibrate_thermal_mismatch.py > reports\setup\thermal_mismatch_console.txt 2>&1
type reports\setup\thermal_mismatch_console.txt
".venv\Scripts\python.exe" scripts\simulation\fit_reference_diagnosers.py > reports\setup\reference_diagnosers_console.txt 2>&1
type reports\setup\reference_diagnosers_console.txt
".venv\Scripts\python.exe" scripts\simulation\build_handover_cohort_v3.py > reports\setup\handover_cohort_v3_console.txt 2>&1
type reports\setup\handover_cohort_v3_console.txt
:end
echo.
echo Finished. Send back: reports\setup\tests_20261204.txt and the three *_console.txt files,
echo configs\simulation\plant_mismatch_v1.json, reference_diagnosers_v1.json, handover_cohort_v3.json,
echo reports\setup\reference_diagnosers_fit.json
pause
