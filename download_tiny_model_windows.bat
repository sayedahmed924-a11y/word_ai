@echo off
setlocal
set "MODEL_DIR=%USERPROFILE%\Documents\WordAIFormatter\models"
set "MODEL_FILE=%MODEL_DIR%\RightNow-Arabic-0.5B-Turbo-q4_k_m.gguf"
if not exist "%MODEL_DIR%" mkdir "%MODEL_DIR%"
echo Downloading optional Arabic mini model (Q4_K_M, about 424 MB)...
curl.exe -L --fail --retry 3 "https://huggingface.co/RightNowAI/RightNow-Arabic-0.5B-Turbo/resolve/main/gguf/RightNow-Arabic-0.5B-Turbo-q4_k_m.gguf" -o "%MODEL_FILE%"
if errorlevel 1 (
  echo Download failed. Check internet access and try again.
  exit /b 1
)
echo.
echo Model saved to:
echo %MODEL_FILE%
echo Install a compatible llama-cpp-python package to enable model-based document classification.
pause
