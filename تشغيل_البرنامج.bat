@echo off
chcp 65001 >nul
cd /d "%~dp0"
python word_ai_formatter.py
if errorlevel 1 (
  echo.
  echo تعذر تشغيل البرنامج. تأكد من تثبيت Python والمتطلبات.
  pause
)
