@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B scripts\verbundprobe318.py %*
set result=%errorlevel%
pause
exit /b %result%
