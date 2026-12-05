@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer and try again.
  pause
  exit /b 1
)
python -c "import PySide6" >nul 2>nul
if errorlevel 1 (
  echo PySide6 is missing. Install it first with:
  echo     python -m pip install PySide6
  pause
  exit /b 1
)
python learning_center.py
if errorlevel 1 (
  echo.
  echo Learning Center stopped with an error.
  pause
)
endlocal
