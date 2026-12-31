@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if "%~1"=="" (
  "runtime\python.exe" -X utf8 -B zentrale318.py --status
  pause
  exit /b 0
)
"runtime\python.exe" -X utf8 -B zentrale318.py %*
set result=%errorlevel%
pause
exit /b %result%
