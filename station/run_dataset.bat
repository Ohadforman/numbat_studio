@echo off
rem Usage: run_dataset.bat SEED COUNT WORKERS
rem   e.g. run_dataset.bat 1 2000 16   -> specs + simulations in %SBS_DATA_DIR%\run_s1
rem Re-running the same command resumes where it stopped.
if "%~3"=="" (echo Usage: run_dataset.bat SEED COUNT WORKERS & pause & exit /b 1)
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
if not exist "%SBS_DATA_DIR%\specs_s%1_%2.jsonl" "%SBS_SIM_PYTHON%" dataset\sampler.py --seed %1 --count %2 --out "%SBS_DATA_DIR%\specs_s%1_%2.jsonl"
"%SBS_SIM_PYTHON%" dataset\runner.py --specs "%SBS_DATA_DIR%\specs_s%1_%2.jsonl" --out "%SBS_DATA_DIR%\run_s%1" --workers %3 --timeout 3600
echo.
echo Copy the "finished:" lines above into the chat if there are failure codes.
pause
