@echo off
setlocal
cd /d "%~dp0"
echo Installing ONNX export requirements...
py -m pip install -r requirements-onnx.txt
if errorlevel 1 (
  echo Failed to install ONNX requirements.
  pause
  exit /b 1
)
echo.
echo Training Arabic paragraph-role model from your local corrections...
py train_paragraph_onnx.py --output models/model_quantized.onnx
if errorlevel 1 (
  echo.
  echo Model was not created. Add more paragraph-role corrections in the HTML app.
  pause
  exit /b 1
)
echo.
echo Done: models\model_quantized.onnx
pause
