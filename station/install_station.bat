@echo off
rem Offline install of the SBS dataset station. Double-click this file.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_station.ps1" %*
echo.
echo Copy the INSTALL REPORT block above into the chat if anything says FAIL.
pause
