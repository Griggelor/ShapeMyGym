@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo 72 Stunden Echtzeit. Der Rechner muss durchlaufen. Ende mit Strg+C. Berichte unter daten\Pruefungen317
"runtime\python.exe" -X utf8 -B scripts\dauerlauf317.py --hours 72
set result=%errorlevel%
if not "%result%"=="0" echo Vorgang nicht abgeschlossen. Bitte Handbuch pruefen.
if "%result%"=="0" echo Vorgang abgeschlossen.
pause
exit /b %result%
