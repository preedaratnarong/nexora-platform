@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo.
echo ========================================================
echo NEXORA AI 16 BRAINS - Online Store Demo
echo ========================================================
echo.

if exist ".venv\Scripts\python.exe" (
    set PYTHON_EXE=.venv\Scripts\python.exe
    echo [OK] Python found at .venv
) else if exist "venv\Scripts\python.exe" (
    set PYTHON_EXE=venv\Scripts\python.exe
    echo [OK] Python found at venv
) else (
    where python > nul 2>&1
    if errorlevel 1 (
        echo.
        echo [ERROR] Python not found
        echo Please install Python 3.11+ from https://www.python.org/
        echo.
        pause
        exit /b 1
    )
    set PYTHON_EXE=python
    echo [OK] Python found in PATH
)

echo.
echo [INFO] Starting server...
echo        URL: http://127.0.0.1:8765
echo.
echo [PAGES]
echo   /pricing    - Package pricing
echo   /login      - Sign up / login
echo   /dashboard  - Account dashboard
echo   /           - Trading console
echo.
echo [EXIT] Press Ctrl+C to stop
echo ========================================================
echo.

"%PYTHON_EXE%" app.py --mode demo --port 8765 --open-browser

if errorlevel 1 (
    echo.
    echo [ERROR] Server failed to start
    echo.
    pause
    exit /b 1
)
