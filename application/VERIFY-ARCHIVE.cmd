@echo off
setlocal
cd /d "%~dp0"
docker compose --env-file .env.gateway -f compose.supabase.yaml -f compose.paired-ledger.yaml exec -T worker python -m scripts.check_archive
if errorlevel 1 echo Archive coverage incomplete. Keep the database originals and check the worker.
pause
