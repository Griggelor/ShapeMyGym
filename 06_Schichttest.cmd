@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo ShapeMyGym - Schichttest mit allen Entscheidungen in beiden Studios
"runtime\python.exe" -X utf8 -B scripts\schichttest.py
if errorlevel 1 (
  pause
  exit /b 1
)
pause
