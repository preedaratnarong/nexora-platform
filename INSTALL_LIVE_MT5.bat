@echo off
cd /d "%~dp0"
echo ============================================
echo  NEXORA - INSTALL MT5 LIVE CONNECTOR
echo ============================================

where py >nul 2>nul
if %errorlevel%==0 (
  set PY_CMD=py -3.11
) else (
  set PY_CMD=python
)

if not exist .venv (
  echo [INFO] Creating .venv...
  %PY_CMD% -m venv .venv
)

if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m pip install MetaTrader5
) else (
  %PY_CMD% -m pip install MetaTrader5
)

if errorlevel 1 (
  echo [ERROR] MetaTrader5 installation failed
  pause
  exit /b 1
)

echo.
echo [OK] MetaTrader5 Connector installed successfully!
pause
