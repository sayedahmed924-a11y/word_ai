"""Optional local Arabic mini-LLM adapter.

The formatter remains fully functional without this module's optional dependency
or model weights. The model only predicts a document category; it never edits text.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_MODEL = None
_MODEL_PATH = None
CATEGORIES = (
    "تقرير إداري", "مستند شؤون طلاب", "محضر اجتماع",
    "كشف بيانات", "مستند مالي", "مستند عام",
)


def default_model_path():
    configured = os.environ.get("WORD_AI_TINY_MODEL")
    if configured:
        return Path(configured)
    return (Path.home() / "Documents" / "WordAIFormatter" / "models" /
            "RightNow-Arabic-0.5B-Turbo-q4_k_m.gguf")


def classify_document_type(text, model_path=None):
    """Return a supported category or None when model/runtime is unavailable."""
    global _MODEL, _MODEL_PATH
    path = Path(model_path) if model_path else default_model_path()
    if not path.is_file():
        return None
    try:
        from llama_cpp import Llama
    except ImportError:
        return None
    try:
        if _MODEL is None or _MODEL_PATH != str(path.resolve()):
            _MODEL = Llama(
                model_path=str(path), n_ctx=512, n_threads=2,
                n_batch=32, n_gpu_layers=0, use_mmap=True, verbose=False,
            )
            _MODEL_PATH = str(path.resolve())
        prompt = (
            "صنف المستند في فئة واحدة فقط من القائمة التالية. "
            "أعد اسم الفئة فقط دون شرح أو إعادة كتابة المحتوى.\n"
            + "، ".join(CATEGORIES) + "\n"
            + "نص المستند:\n" + str(text)[:2500] + "\nالفئة:"
        )
        result = _MODEL(
            prompt, max_tokens=32, temperature=0.0, top_p=1.0,
            stop=["\n", "،", "."],
        )
        answer = result["choices"][0]["text"].strip().strip('"«»')
        return answer if answer in CATEGORIES else None
    except Exception:
        return None
