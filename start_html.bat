@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python غير مثبت. ثبّت Python 3.10 أو أحدث ثم أعد المحاولة.
  pause
  exit /b 1
)
echo [1/3] تثبيت محرك Word AI ومتطلبات ONNX CPU...
py -m pip install --disable-pip-version-check -r requirements-html.txt
if errorlevel 1 (
  echo تعذر تثبيت المتطلبات. تحقق من تثبيت Python واتصال الإنترنت لأول تثبيت فقط.
  pause
  exit /b 1
)
echo [2/3] فحص ملفات النموذج...
if exist "models\model_quantized.onnx" (
  echo تم العثور على نموذج الفقرات العربي.
) else (
  echo لم يتم العثور على models\model_quantized.onnx.
  echo سيعمل التنسيق الأساسي والتعلم المحلي، لكن استدلال ONNX لن يتاح حتى تضع النموذج في مجلد models.
)
echo [3/3] تشغيل الخادم المحلي...
start "Word AI Local Server" cmd /k py html_server.py
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8765
echo الصفحة: http://127.0.0.1:8765
echo اترك نافذة الخادم مفتوحة أثناء الاستخدام.
pause
