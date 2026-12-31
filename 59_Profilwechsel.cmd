@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B wechsel320.py %*
set result=%errorlevel%
if "%~1"=="" pause
exit /b %result%
