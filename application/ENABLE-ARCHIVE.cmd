@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (python scripts\enable_archive.py) else (py -3 scripts\enable_archive.py)
pause
