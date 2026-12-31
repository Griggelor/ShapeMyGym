@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -X utf8 -B tests\browser\run.py --leitung %*
set result=%errorlevel%
pause
exit /b %result%
