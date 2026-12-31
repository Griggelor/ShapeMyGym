@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  echo Bitte das vollstaendige Testpaket entpacken.
  pause
  exit /b 1
)
if /I "%~1"=="--katalog" goto options
if /I "%~1"=="--manager" goto options
if /I "%~1"=="--json" goto options
if not "%~1"=="" goto compare
echo ShapeMyGym - Managerwechsel am Simulator mit temporaeren Testdaten
"runtime\python.exe" -X utf8 -B scripts\generationstest.py
goto done
:options
"runtime\python.exe" -X utf8 -B scripts\generationstest.py %*
exit /b %errorlevel%
:compare
echo ShapeMyGym - Vergleich mit dem ausgewaehlten lokalen Manager-Ordner
"runtime\python.exe" -X utf8 -B scripts\generationstest.py --manager "%~f1"
:done
if errorlevel 1 (
  pause
  exit /b 1
)
pause
exit /b 0
