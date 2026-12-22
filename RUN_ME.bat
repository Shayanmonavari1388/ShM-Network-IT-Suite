@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not exist logs mkdir logs
set "LOG=logs\install_run.log"
echo Sh.M Network ^& IT Suite > "%LOG%"

set "PY_CMD="
py -3.13 -c "import sys" >nul 2>&1 && set "PY_CMD=py -3.13"
if not defined PY_CMD py -3.12 -c "import sys" >nul 2>&1 && set "PY_CMD=py -3.12"
if not defined PY_CMD python -c "import sys; raise SystemExit(0 if (3,12) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1 && set "PY_CMD=python"
if not defined PY_CMD (
  echo Python 3.12 or 3.13 was not found.
  echo Install it from https://www.python.org/downloads/ and enable "Add python.exe to PATH".
  echo Python 3.12 or 3.13 was not found. >> "%LOG%"
  start https://www.python.org/downloads/
  pause
  exit /b 1
)

if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  %PY_CMD% -m venv .venv >> "%LOG%" 2>&1
  if errorlevel 1 goto :failed
)
echo Installing dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip >> "%LOG%" 2>&1
.venv\Scripts\python.exe -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto :failed
echo Starting Sh.M Network ^& IT Suite...
.venv\Scripts\python.exe main.py
if errorlevel 1 goto :failed
exit /b 0

:failed
echo.
echo Something went wrong. See logs\install_run.log and logs\crash.log.
pause
exit /b 1
