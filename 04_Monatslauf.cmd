@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo ShapeMyGym - zwei Studios, je 35 Spieltage im Testnetz
echo Der Lauf verwendet temporaere Daten und kann einige Minuten dauern.
"runtime\python.exe" -X utf8 -B scripts\spielmonat.py
if errorlevel 1 (
  echo Monatslauf fehlgeschlagen. Bitte die obigen Meldungen pruefen.
  pause
  exit /b 1
)
pause
