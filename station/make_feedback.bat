@echo off
rem Builds the feedback report for the development side (Mac / chat).
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
"%SBS_SIM_PYTHON%" station\make_feedback.py --data-dir "%SBS_DATA_DIR%"
echo.
echo Paste the SBS FEEDBACK block in the chat, or bring the FEEDBACK_*.zip back on USB.
pause
