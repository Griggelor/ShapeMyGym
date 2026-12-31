@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B zentrale318.py --join Kontrolle %*
set result=%errorlevel%
if not "%result%"=="0" pause
exit /b %result%
