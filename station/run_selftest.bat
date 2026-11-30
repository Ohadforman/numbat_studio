@echo off
rem Full station self-test (20-40 min). Add --quick for a 5 minute version.
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
"%SBS_SIM_PYTHON%" station\selftest.py --data-dir "%SBS_DATA_DIR%" %*
echo.
echo Copy the STATION REPORT block above into the chat.
pause
