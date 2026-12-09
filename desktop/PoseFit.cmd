@echo off
rem Launch the official PoseFit H30 desktop GUI (Webcam selected by default).
setlocal
set PYTHONDONTWRITEBYTECODE=1
set PYTHONUTF8=1
"%~dp0.venv\Scripts\python.exe" -B "%~dp0runs\posefit_experiment_09h30_final_application_acceptance_v1\launch.py" --webcam %*
exit /b %errorlevel%
