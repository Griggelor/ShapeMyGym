@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Paket entpacken. Windows-Laufzeit fehlt.
  pause
  exit /b 1
)
"runtime\python.exe" -X utf8 -B scripts\check_portable.py
if errorlevel 1 goto failed
"runtime\python.exe" -X utf8 -B -m unittest discover -s tests -v
if errorlevel 1 goto failed
echo.
echo Selbsttest erfolgreich abgeschlossen.
pause
exit /b 0
:failed
echo Selbsttest fehlgeschlagen. Bitte die obigen Meldungen pruefen.
pause
exit /b 1
