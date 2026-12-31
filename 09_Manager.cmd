@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Paket entpacken. Windows-Laufzeit fehlt.
  pause
  exit /b 1
)
if /I "%~x1"==".fitlink" (
  "runtime\python.exe" -X utf8 -B studio.py --lab-manager --link "%~f1"
) else (
  "runtime\python.exe" -X utf8 -B studio.py --lab-manager %*
)
if errorlevel 1 (
  echo Start oder Ausfuehrung fehlgeschlagen. Siehe START_HIER.txt
  pause
  exit /b 1
)
