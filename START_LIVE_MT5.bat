@echo off
cd /d "%~dp0"
echo ============================================
echo  NEXORA AI 16 BRAINS - START LIVE MT5 MODE
echo ============================================

if not exist .venv\Scripts\python.exe (
  echo [INFO] Environment not found. Running setup...
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3.11 -m venv .venv || py -m venv .venv
  ) else (
    python -m venv .venv
  )
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  .venv\Scripts\python.exe -m pip install MetaTrader5
)

if not exist .env (
  if exist .env.example copy .env.example .env >nul
  echo Created .env file. Please enter MT5 details in .env
  notepad .env
  pause
  exit /b 0
)

set NEXORA_MODE=live
.venv\Scripts\python.exe app.py --mode live --open-browser
if errorlevel 1 pause
