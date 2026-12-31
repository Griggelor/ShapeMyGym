@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not "%~1"=="" goto cli
"runtime\python.exe" -X utf8 -B notfall318.py --assist
set result=%errorlevel%
pause
exit /b %result%
:cli
"runtime\python.exe" -X utf8 -B notfall318.py %*
exit /b %errorlevel%
