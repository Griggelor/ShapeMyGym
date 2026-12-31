@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte zuerst das vollstaendige Paket entpacken.
  pause
  exit /b 1
)
if "%~1"=="" (
  "runtime\python.exe" -X utf8 -B scripts\eingang37.py --menu
) else (
  "runtime\python.exe" -X utf8 -B scripts\eingang37.py %*
)
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
