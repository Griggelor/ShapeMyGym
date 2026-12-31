@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B labor_restore.py
if errorlevel 1 (
  pause
  exit /b 1
)
pause
