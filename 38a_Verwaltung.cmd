@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B betrieb316.py --again Manager
if errorlevel 1 (
  echo Start fehlgeschlagen. Siehe Handbuch.html
  pause
  exit /b 1
)
