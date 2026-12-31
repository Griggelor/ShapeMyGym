@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Testpaket entpacken.
  pause
  exit /b 1
)
"runtime\python.exe" -X utf8 -B tests\browser\run.py --operations %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
