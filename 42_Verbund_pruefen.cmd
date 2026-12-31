@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B scripts\verbundprobe316.py
set result=%errorlevel%
if not "%result%"=="0" echo Test fehlgeschlagen. Hinweise im Handbuch unter Testverbund.
if "%result%"=="0" echo Alle vier Bereiche erfolgreich getestet.
pause
exit /b %result%
