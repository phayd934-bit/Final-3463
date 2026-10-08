@echo off
REM ======================================================================
REM  setup_windows.bat - one-time setup for Person A's scripts
REM  Double-click this file. It will:
REM    1. find Python (or install Python 3.12 with winget if it is missing)
REM    2. create a virtual environment in this folder (.venv)
REM    3. install the packages in requirements.txt
REM    4. check that everything imports
REM  Details are written to setup_log.txt in this folder.
REM ======================================================================
setlocal
cd /d "%~dp0"
set "LOG=%~dp0setup_log.txt"
echo Person A setup log - %date% %time% > "%LOG%"

echo [1/4] Looking for Python...
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY ( python --version >nul 2>&1 && set "PY=python" )
if not defined PY (
    echo       Python not found - installing Python 3.12 with winget...
    winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
    set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
%PY% --version
%PY% --version >> "%LOG%" 2>&1

echo [2/4] Creating virtual environment .venv ...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv >> "%LOG%" 2>&1
if not exist ".venv\Scripts\python.exe" (
    echo       ERROR: could not create the virtual environment - see setup_log.txt
    pause
    exit /b 1
)

echo [3/4] Installing packages (a few minutes)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >> "%LOG%" 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt >> "%LOG%" 2>&1

echo [4/4] Checking...
".venv\Scripts\python.exe" -c "import requests, pandas, numpy, geopandas, pyogrio, shapely, pyproj, matplotlib, rapidfuzz; print('All packages import OK')" >> "%LOG%" 2>&1
findstr /C:"import OK" "%LOG%" >nul && (echo       All packages import OK) || (echo       Something failed - open setup_log.txt)

echo.
echo Setup finished. To run Person A's pipeline, double-click run_person_a.bat
pause
