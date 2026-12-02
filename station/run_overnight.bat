@echo off
rem Unattended run (overnight): self-test, validation vs papers, convergence study,
rem 500-design pilot dataset, feedback report. The PC will not go to sleep while it runs.
rem Leave the window open. In the morning copy the SBS FEEDBACK block into the chat.
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
"%SBS_SIM_PYTHON%" station\run_overnight.py
echo.
echo Overnight run finished. Copy the SBS FEEDBACK block above into the chat.
pause
