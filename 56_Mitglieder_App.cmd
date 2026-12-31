@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B mitglieder319.py %*
set result=%errorlevel%
if not "%result%"=="0" pause
exit /b %result%
