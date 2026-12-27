@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1 || (echo Start Docker Desktop in Linux container mode. & pause & exit /b 1)
where py >nul 2>&1
if errorlevel 1 (python scripts\configure_pair.py) else (py -3 scripts\configure_pair.py)
if errorlevel 1 goto failed
if not exist .env.archive copy /y .env.archive.example .env.archive >nul
docker compose -f compose.supabase.yaml up --build -d --wait
if errorlevel 1 goto failed
start "" "http://127.0.0.1:8100/"
start "" notepad.exe DEPLOY.md
exit /b 0
:failed
echo Check DEPLOY.md. Keep passwords and keys private.
pause
exit /b 1
