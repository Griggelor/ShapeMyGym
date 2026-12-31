@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Lokaler Test mit Wegwerfdaten. Der Test beendet nur seinen eigenen Testdienst.
"runtime\python.exe" -X utf8 -B scripts\serverprobe315.py
if errorlevel 1 goto failed
"runtime\python.exe" -X utf8 -B scripts\monatsprobe315.py
if errorlevel 1 goto failed
echo Serverprobe und synthetischer Abrechnungsmonat bestanden.
pause
exit /b 0
:failed
echo Pruefung fehlgeschlagen. Siehe Handbuch.html
pause
exit /b 1
