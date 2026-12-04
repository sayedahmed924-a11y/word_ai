@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/5] Installing compact ONNX and Word dependencies...
py -m pip install -r requirements-onnx.txt
if errorlevel 1 goto :error
py -m pip install -r requirements-html.txt
if errorlevel 1 goto :error

echo [2/5] Generating 36 formatted Arabic Word examples...
py training_library\build_professional_library.py
if errorlevel 1 goto :error
py training_library\build_extended_word_library.py
if errorlevel 1 goto :error

echo [3/5] Creating starter examples and extracting roles from DOCX styles...
py seed_arabic_feedback.py --output training_library\generated\paragraph_role_feedback.json
if errorlevel 1 goto :error
py training_library\extract_word_role_training.py --input-dir training_library\generated\word --output training_library\generated\paragraph_role_feedback.json --append
if errorlevel 1 goto :error

echo [4/5] Training and quantizing the contextual paragraph model...
py train_paragraph_onnx.py --feedback training_library\generated\paragraph_role_feedback.json --output models\model_quantized.onnx
if errorlevel 1 goto :error

echo [5/5] Model and training files are ready.
echo Model: models\model_quantized.onnx
echo Labels: models\model_quantized.labels.json
echo Word corpus: training_library\generated\word
echo Dataset: training_library\generated\paragraph_role_feedback.json
pause
exit /b 0

:error
echo.
echo An error occurred. Check Python and the requirements above.
pause
exit /b 1
