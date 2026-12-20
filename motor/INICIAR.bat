@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
 echo Execute PREPARAR.bat primeiro.
 pause
 exit /b 1
)
if not exist "modelos\large-v3\model.bin" (
 echo Execute PREPARAR.bat primeiro.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" motor.py menu
set RC=%ERRORLEVEL%
pause
exit /b %RC%
