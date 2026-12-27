@echo off
cd /d "%~dp0"
docker compose -f compose.supabase.yaml exec -T worker python -m scripts.paired_status
pause
