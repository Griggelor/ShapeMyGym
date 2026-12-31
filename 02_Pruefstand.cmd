@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Paket entpacken. Windows-Laufzeit fehlt.
  pause
  exit /b 1
)
"runtime\python.exe" -X utf8 -B -m app.sim_cases
if errorlevel 1 goto failed
echo.
echo Szenarien erfolgreich abgeschlossen.
pause
exit /b 0
:failed
echo Szenarien fehlgeschlagen. Bitte die obigen Meldungen pruefen.
pause
exit /b 1
