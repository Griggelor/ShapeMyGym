@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B monitor317.py --root "daten\Kontrollstelle317" --open-only
if errorlevel 1 (
  echo Start fehlgeschlagen. Siehe Handbuch.html
  pause
  exit /b 1
)
