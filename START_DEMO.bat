@echo off
cd /d "%~dp0"
echo ============================================
echo  NEXORA AI 16 BRAINS - START DEMO MODE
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
)

set NEXORA_MODE=demo
.venv\Scripts\python.exe app.py --mode demo --open-browser
if errorlevel 1 pause
