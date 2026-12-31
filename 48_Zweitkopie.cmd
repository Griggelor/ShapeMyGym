@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Zweitziel nach Handbuch zuordnen. Ohne Parameter wird nur die Hilfe angezeigt.
if "%~1"=="" (
  "runtime\python.exe" -X utf8 -B archiv317.py --help
  pause
  exit /b 0
)
"runtime\python.exe" -X utf8 -B archiv317.py %*
set result=%errorlevel%
if not "%result%"=="0" echo Vorgang nicht abgeschlossen. Bitte Handbuch pruefen.
if "%result%"=="0" echo Vorgang abgeschlossen.
pause
exit /b %result%
