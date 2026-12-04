@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/3] Installing lightweight ONNX requirements...
py -m pip install -r requirements-onnx.txt
if errorlevel 1 goto :error

echo [2/3] Creating or extending the Arabic starter correction library...
py seed_arabic_feedback.py
if errorlevel 1 goto :error

echo [3/3] Training and quantizing the contextual paragraph model...
py train_paragraph_onnx.py --output models/model_quantized.onnx
if errorlevel 1 goto :error

echo.
echo Completed. Model: models\model_quantized.onnx
echo Labels: models\model_quantized.labels.json
pause
exit /b 0

:error
echo.
echo An error occurred. Check Python and the requirements above.
pause
exit /b 1
