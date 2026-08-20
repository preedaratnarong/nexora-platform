@echo off
cd /d "%~dp0"
echo ============================================================
echo  NEXORA AI 16 BRAINS - RUN 5 USERS / INSTANCES (PORTS 8761-8765)
echo ============================================================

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

echo [1/5] Starting User 1 on http://127.0.0.1:8761
start "NEXORA User 1 (Port 8761)" cmd /k ".venv\Scripts\python.exe app.py --user user1 --port 8761"

echo [2/5] Starting User 2 on http://127.0.0.1:8762
start "NEXORA User 2 (Port 8762)" cmd /k ".venv\Scripts\python.exe app.py --user user2 --port 8762"

echo [3/5] Starting User 3 on http://127.0.0.1:8763
start "NEXORA User 3 (Port 8763)" cmd /k ".venv\Scripts\python.exe app.py --user user3 --port 8763"

echo [4/5] Starting User 4 on http://127.0.0.1:8764
start "NEXORA User 4 (Port 8764)" cmd /k ".venv\Scripts\python.exe app.py --user user4 --port 8764"

echo [5/5] Starting User 5 on http://127.0.0.1:8765
start "NEXORA User 5 (Port 8765)" cmd /k ".venv\Scripts\python.exe app.py --user user5 --port 8765"

echo.
echo ============================================================
echo  ALL 5 USERS STARTED SUCCESSFULLY!
echo ------------------------------------------------------------
echo  User 1: http://127.0.0.1:8761  (Settings: data/settings_user1.json)
echo  User 2: http://127.0.0.1:8762  (Settings: data/settings_user2.json)
echo  User 3: http://127.0.0.1:8763  (Settings: data/settings_user3.json)
echo  User 4: http://127.0.0.1:8764  (Settings: data/settings_user4.json)
echo  User 5: http://127.0.0.1:8765  (Settings: data/settings_user5.json)
echo ============================================================
pause
