@echo off
cd /d "%~dp0"
echo ============================================
echo  NEXORA AI 16 BRAINS - INSTALL DEMO MODE
echo ============================================
where py >nul 2>nul
if %errorlevel%==0 (
  set PY_CMD=py -3.11
) else (
  set PY_CMD=python
)

if not exist .venv (
  %PY_CMD% -m venv .venv
  if errorlevel 1 goto :error
)

if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m pip install -r requirements.txt
) else (
  %PY_CMD% -m pip install -r requirements.txt
)

if not exist .env (
  if exist .env.example copy .env.example .env >nul
)

echo.
echo [OK] Installation finished! Double click RUN.bat or START_DEMO.bat
pause
exit /b 0

:error
echo [ERROR] Installation failed
pause
exit /b 1
