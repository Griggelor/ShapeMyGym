@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Paket entpacken. Windows-Laufzeit fehlt.
  pause
  exit /b 1
)
"runtime\python.exe" -X utf8 -B studio.py --lab-server %*
if errorlevel 1 (
  echo Start oder Ausfuehrung fehlgeschlagen. Siehe START_HIER.txt
  pause
  exit /b 1
)
