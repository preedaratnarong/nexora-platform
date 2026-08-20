@echo off
cd /d "%~dp0"
echo ============================================
echo  NEXORA AI 16 BRAINS - 1-CLICK PORTABLE LAUNCHER
echo ============================================

if not exist .venv\Scripts\python.exe (
  echo [INFO] Creating Python Virtual Environment (.venv)...
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3.11 -m venv .venv || py -m venv .venv
  ) else (
    python -m venv .venv
  )
  if not exist .venv\Scripts\python.exe (
    echo [ERROR] Python not found! Please install Python 3.11+
    pause
    exit /b 1
  )
  echo [INFO] Installing requirements...
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)

if not exist .env (
  if exist .env.example copy .env.example .env >nul
)

set PORT=8765
start "" "http://127.0.0.1:%PORT%"
.venv\Scripts\python.exe app.py --port %PORT%
if errorlevel 1 pause
