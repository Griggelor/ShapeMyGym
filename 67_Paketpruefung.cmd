@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo ShapeMyGym - 50 Starts mit Testdaten. Die Pruefung dauert mehrere Minuten.
"runtime\python.exe" -X utf8 -B scripts\paket360.py
set result=%errorlevel%
pause
exit /b %result%
