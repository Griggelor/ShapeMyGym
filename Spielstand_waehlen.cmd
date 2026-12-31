@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo ShapeMyGym - Studio-Simulator
echo Jeder Spielstand enthaelt eigene Daten fuer Nord und Sued.
echo.
for /L %%N in (1,1,9) do (
    if exist "daten\spiel-%%N.sqlite3" (echo %%N   Fortsetzen) else (echo %%N   Neues Studio)
)
echo.
choice /C 123456789Q /N /M "Spielstand 1-9 oder Q zum Beenden: "
if errorlevel 10 exit /b 0
if errorlevel 1 call 01_Simulator.cmd --slot %errorlevel%
