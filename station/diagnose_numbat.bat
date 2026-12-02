@echo off
rem Explains why NumBAT (nb_fortran) does not load. Paste the NUMBAT DIAGNOSIS block in the chat.
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
"%SBS_SIM_PYTHON%" station\diagnose_numbat.py
echo.
echo Copy the NUMBAT DIAGNOSIS block above into the chat.
pause
