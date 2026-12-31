@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B server315.py --portable --watch
if errorlevel 1 (
  echo Start oder Betrieb fehlgeschlagen. Siehe Handbuch.html
  pause
  exit /b 1
)
