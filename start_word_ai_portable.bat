@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "WordAIWeb\WordAIWeb.exe" (
  echo لم يتم العثور على ملفات البرنامج. فك ضغط الحزمة كاملة أولاً.
  pause
  exit /b 1
)
echo جاري تشغيل خادم Word AI المحلي...
start "Word AI Server" "%~dp0WordAIWeb\WordAIWeb.exe"
timeout /t 4 /nobreak >nul
start "" "http://127.0.0.1:8765"
echo اترك نافذة Word AI Server مفتوحة أثناء الاستخدام.
