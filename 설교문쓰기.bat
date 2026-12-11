@echo off
chcp 65001 > nul
cd /d "%~dp0"
netstat -ano | findstr ":8501 " | findstr "LISTENING" > nul 2>&1
if %errorlevel%==0 (start "" "http://localhost:8501" & exit /b 0)
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (
    python -c "import streamlit" > nul 2>&1
    if %errorlevel%==0 (set "PY=python") else (
        echo 처음 실행: 패키지 설치 중...
        python -m venv .venv || (echo Python 설치 시 "Add python.exe to PATH" 를 체크해 주세요. & pause & exit /b 1)
        ".venv\Scripts\python.exe" -m pip install -r requirements.txt
        set "PY=.venv/Scripts/python.exe"
    )
)
"%PY%" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false
if errorlevel 1 pause
