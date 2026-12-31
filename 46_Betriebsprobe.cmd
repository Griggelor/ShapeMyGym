@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Ausfallprobe und Wiederherstellung
"runtime\python.exe" -X utf8 -B scripts\betriebsprobe317.py
set result=%errorlevel%
if not "%result%"=="0" echo Vorgang nicht abgeschlossen. Bitte Handbuch pruefen.
if "%result%"=="0" echo Vorgang abgeschlossen.
pause
exit /b %result%
