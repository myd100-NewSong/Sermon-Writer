@echo off
setlocal
cd /d "%~dp0"
title Sermon Writer

rem If the app is already running, just open the browser.
netstat -ano | findstr /R /C:":8501 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
  start "" "http://localhost:8501"
  exit /b 0
)

rem Find Python.
set "PYCMD="
py -3 -c "import sys" >nul 2>&1 && set "PYCMD=py -3"
if not defined PYCMD python -c "import sys" >nul 2>&1 && set "PYCMD=python"
if not defined PYCMD (
  echo Python was not found.
  echo Install Python from https://www.python.org/downloads/
  echo and check "Add python.exe to PATH" on the first setup screen.
  echo.
  pause
  exit /b 1
)

rem First run: create the virtual environment.
if not exist ".venv\Scripts\python.exe" (
  echo First run - preparing. This can take a few minutes.
  %PYCMD% -m venv .venv || goto fail
)

rem Install packages if they are missing.
".venv\Scripts\python.exe" -c "import streamlit" >nul 2>&1
if errorlevel 1 (
  echo Installing required packages. Please wait.
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)

rem Skip Streamlit's first-run email prompt.
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  mkdir "%USERPROFILE%\.streamlit" >nul 2>&1
  > "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
  >> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""
)

echo Starting Sermon Writer. Close this window to quit.
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false
if errorlevel 1 goto fail
exit /b 0

:fail
echo.
echo Something went wrong. Please check Python and your internet connection.
pause
exit /b 1
