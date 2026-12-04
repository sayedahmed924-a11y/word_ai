@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -c "import docx" >nul 2>&1
if errorlevel 1 (
  echo Installing python-docx...
  py -m pip install -r requirements-html.txt
)
py training_library\build_professional_library.py
echo.
pause
