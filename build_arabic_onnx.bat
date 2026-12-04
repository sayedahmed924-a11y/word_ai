@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/5] Installing compact ONNX and Word dependencies...
py -m pip install -r requirements-onnx.txt
if errorlevel 1 goto :error
py -m pip install -r requirements-html.txt
if errorlevel 1 goto :error

echo [2/5] Generating 100,000 formatted Arabic Word documents...
py training_library\build_100k_word_corpus.py --count 100000
if errorlevel 1 goto :error

echo [3/5] Extracting balanced training examples from the 100,000 DOCX files...
if not exist build mkdir build
py training_library\extract_large_word_corpus.py --input-dir training_library\generated\word_100k --output build\paragraph_role_feedback_100k.json --max-per-role 2000
if errorlevel 1 goto :error

echo [4/5] Training and quantizing the compact contextual model...
py train_paragraph_onnx.py --feedback build\paragraph_role_feedback_100k.json --output models\model_quantized.onnx --epochs 25
if errorlevel 1 goto :error

echo [5/5] Complete.
echo Word corpus: training_library\generated\word_100k
echo Dataset: build\paragraph_role_feedback_100k.json
echo Model: models\model_quantized.onnx
echo Note: 100,000 DOCX files may require substantial disk space and time.
pause
exit /b 0

:error
echo.
echo An error occurred. Check Python, disk space, and the requirements above.
pause
exit /b 1
