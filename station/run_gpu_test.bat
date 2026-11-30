@echo off
rem GPU-only check (PyTorch, CUDA, RTX 5070 support, speed, training benchmark). ~1 minute.
if not exist "C:\SBS\sbs_env.bat" (echo [FAIL] I100 run install_station.bat first & pause & exit /b 1)
call "C:\SBS\sbs_env.bat"
cd /d "%SBS_REPO%"
"%SBS_TRAIN_PYTHON%" station\selftest.py --gpu-only --gpu-seconds 30
pause
