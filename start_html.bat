@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python غير مثبت. ثبّت Python 3.10 أو أحدث ثم أعد المحاولة.
  pause
  exit /b 1
)
py -m pip install -r requirements-html.txt
if errorlevel 1 (
  echo تعذر تثبيت المتطلبات.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8765
py html_server.py
pause
