@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B server315.py --open-only
if errorlevel 1 (
  echo Zuerst 35_Server.cmd starten. Siehe Handbuch.html
  pause
  exit /b 1
)
