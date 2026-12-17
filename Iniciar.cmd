@echo off
cd /d "%~dp0"
if exist "runtime\pythonw.exe" (
  start "" "%~dp0runtime\pythonw.exe" -B "%~dp0main.py"
) else if exist ".venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" -B "%~dp0main.py"
) else (
  echo Instala las dependencias segun el archivo README.md
  pause
)
