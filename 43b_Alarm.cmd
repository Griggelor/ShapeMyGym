@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B betrieb317.py --again Alarm
if errorlevel 1 (
  echo Start fehlgeschlagen. Siehe Handbuch.html
  pause
  exit /b 1
)
