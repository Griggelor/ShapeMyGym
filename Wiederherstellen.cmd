@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" (
  echo Bitte das gesamte ZIP entpacken. Python-Laufzeit fehlt.
  pause
  exit /b 1
)
"runtime\python.exe" -X utf8 -B "%~dp0restore.py"
set "FITRC=%ERRORLEVEL%"
pause
exit /b %FITRC%
