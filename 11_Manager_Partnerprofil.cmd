@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Paket entpacken. Windows-Laufzeit fehlt.
  pause
  exit /b 1
)
if not "%~1"=="" goto select
"runtime\python.exe" -X utf8 -B studio.py --lab-manager --profil "Anbindungen\Lokal.json"
goto done
:select
"runtime\python.exe" -X utf8 -B studio.py --lab-manager --profil %*
:done
if errorlevel 1 (
  echo Start oder Ausfuehrung fehlgeschlagen. Siehe Handbuch.html
  pause
  exit /b 1
)
