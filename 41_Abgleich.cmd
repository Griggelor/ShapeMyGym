@echo off
setlocal
cd /d "%~dp0" || exit /b 2
if not "%~1"=="" goto cli
"runtime\python.exe" -X utf8 -B scripts\abgleich316.py --dialog
set result=%errorlevel%
echo Anleitung unter docs\abgleich316.md
pause
exit /b %result%
:cli
"runtime\python.exe" -X utf8 -B scripts\abgleich316.py %*
exit /b %errorlevel%
