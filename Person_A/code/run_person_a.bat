@echo off
REM Runs Person A's pipeline with this folder's virtual environment.
REM Options are passed on, e.g.:  run_person_a.bat --skip a6
REM                               run_person_a.bat --integrated "..\..\Person_D\integrated.csv"
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" run_person_a.py %*
pause
