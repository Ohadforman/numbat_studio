@echo off
rem Usage: run_station_validation.bat WORKERS   (e.g. 8)
rem Runs the simulation-vs-papers validation and the solver convergence study ON THE STATION
rem (results in validation\results_station) so make_feedback.bat can compare them with the Mac.
if "%~1"=="" (echo Usage: run_station_validation.bat WORKERS & pause & exit /b 1)
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
set "SBS_RESULTS_DIR=%SBS_REPO%\validation\results_station"
"%SBS_SIM_PYTHON%" validation\run_validation.py %1
"%SBS_SIM_PYTHON%" validation\convergence_study.py %1
echo.
echo Done. Now run station\make_feedback.bat
pause
