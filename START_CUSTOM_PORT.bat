@echo off
cd /d "%~dp0"
echo ============================================================
echo  NEXORA AI 16 BRAINS - START SPECIFIC USER / PORT
echo ============================================================
set /p USER_NAME="Enter User Name (e.g. user1): "
set /p USER_PORT="Enter Port Number (e.g. 8001): "
set /p USER_MODE="Enter Mode (demo or live) [Default: demo]: "

if "%USER_NAME%"=="" set USER_NAME=user1
if "%USER_PORT%"=="" set USER_PORT=8001
if "%USER_MODE%"=="" set USER_MODE=demo

if not exist .venv\Scripts\python.exe (
  echo [INFO] Preparing Python environment...
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3.11 -m venv .venv || py -m venv .venv
  ) else (
    python -m venv .venv
  )
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)

echo.
echo Starting User: %USER_NAME% | Port: %USER_PORT% | Mode: %USER_MODE%
start "" "http://127.0.0.1:%USER_PORT%"
.venv\Scripts\python.exe app.py --user %USER_NAME% --port %USER_PORT% --mode %USER_MODE%
if errorlevel 1 pause
