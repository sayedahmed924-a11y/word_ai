"""Optional local multilingual-E5 ONNX semantic encoder.

This is a compact contextual embedding layer for Arabic/multilingual text.
It measures semantic proximity and paragraph cohesion; it is NOT a generative
LLM and must not be treated as a complete word-sense/coreference solver.
Model files are downloaded separately and inference remains fully offline.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from functools import lru_cache
from typing import Iterable

DEFAULT_MODEL_DIR = Path(__file__).resolve().parent / "models" / "contextual_arabic"
MODEL_ID = "volantis-labs/multilingual-e5-small"
MAX_TOKENS = 256


def model_status(model_dir: str | Path | None = None) -> dict:
    root = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    required = {
        "model": root / "model.onnx",
        "tokenizer": root / "tokenizer.json",
        "config": root / "config.json",
    }
    missing = [name for name, path in required.items() if not path.is_file()]
    return {
        "available": not missing,
        "model_id": MODEL_ID,
        "model_dir": str(root),
        "missing_files": missing,
        "offline_inference": True,
        "max_tokens": MAX_TOKENS,
        "note": "يجب تنزيل ملفات النموذج مرة واحدة؛ بعد ذلك يعمل التحليل دون إنترنت.",
    }


def _split_sentences(text: str) -> list[str]:
    import re
    return [part.strip() for part in re.split(r"(?<=[.!؟؛])\\s+|\\n+", str(text or "")) if part.strip()]


class ContextualArabicEncoder:
    """Lazy CPU ONNX encoder; one thread and short sequences suit 4-GB PCs."""

    def __init__(self, model_dir: str | Path | None = None, threads: int = 1):
        self.model_dir = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
        status = model_status(self.model_dir)
        if not status["available"]:
            raise FileNotFoundError("Missing contextual model files: " + ", ".join(status["missing_files"]))
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise RuntimeError("Install optional dependencies from requirements-contextual.txt") from exc

        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, int(threads))
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(
            str(self.model_dir / "model.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.tokenizer = Tokenizer.from_file(str(self.model_dir / "tokenizer.json"))
        self.input_names = {item.name for item in self.session.get_inputs()}
        self.output_names = [item.name for item in self.session.get_outputs()]
        self.max_tokens = min(MAX_TOKENS, 512)

    def encode(self, text: str, prefix: str = "query: ") -> list[float]:
        import numpy as np

        encoded = self.tokenizer.encode(prefix + str(text or ""), add_special_tokens=True)
        ids = encoded.ids[: self.max_tokens]
        mask = encoded.attention_mask[: self.max_tokens]
        pad_id = self.tokenizer.token_to_id("[PAD]")
        if pad_id is None:
            pad_id = 1
        pad_count = self.max_tokens - len(ids)
        ids = ids + [pad_id] * pad_count
        mask = mask + [0] * pad_count
        feeds = {}
        if "input_ids" in self.input_names:
            feeds["input_ids"] = np.asarray([ids], dtype=np.int64)
        if "attention_mask" in self.input_names:
            feeds["attention_mask"] = np.asarray([mask], dtype=np.int64)
        if "token_type_ids" in self.input_names:
            feeds["token_type_ids"] = np.zeros((1, self.max_tokens), dtype=np.int64)
        outputs = self.session.run(None, feeds)
        output = outputs[0]
        if output.ndim == 3:
            hidden = output[0]
            weights = np.asarray(mask, dtype=np.float32)[:, None]
            vector = (hidden * weights).sum(axis=0) / max(float(weights.sum()), 1.0)
        elif output.ndim == 2:
            vector = output[0]
        else:
            raise RuntimeError(f"Unexpected ONNX output shape: {output.shape}")
        norm = float(np.linalg.norm(vector))
        if norm:
            vector = vector / norm
        return vector.astype(np.float32).tolist()

    @staticmethod
    def cosine(left: list[float], right: list[float]) -> float:
        if not left or len(left) != len(right):
            return 0.0
        return max(-1.0, min(1.0, sum(a * b for a, b in zip(left, right))))

    def compare(self, left: str, right: str) -> dict:
        a = self.encode(left)
        b = self.encode(right)
        score = self.cosine(a, b)
        return {"similarity": round(score, 4), "method": "multilingual-e5-small cosine similarity"}

    def analyze_paragraphs(self, paragraphs: Iterable[str]) -> dict:
        texts = [str(value or "").strip() for value in paragraphs if str(value or "").strip()]
        if len(texts) < 2:
            return {
                "analyzer": "multilingual_e5_context_v1",
                "status": "insufficient_text",
                "paragraphs": [],
                "integrity": {"source_text_modified": False},
            }
        vectors = [self.encode(text, prefix="passage: ") for text in texts]
        links = []
        for index in range(len(vectors) - 1):
            score = self.cosine(vectors[index], vectors[index + 1])
            links.append({
                "left_paragraph": index,
                "right_paragraph": index + 1,
                "similarity": round(score, 4),
                "interpretation": (
                    "تقارب دلالي مرتفع نسبيًا" if score >= 0.78 else
                    "تقارب متوسط؛ راجع الانتقال" if score >= 0.60 else
                    "انتقال دلالي ملحوظ؛ قد يحتاج رابطًا أو عنوانًا"
                ),
                "is_decision": False,
            })
        return {
            "analyzer": "multilingual_e5_context_v1",
            "status": "ready",
            "model_id": MODEL_ID,
            "paragraph_count": len(texts),
            "adjacent_links": links,
            "integrity": {"source_text_modified": False, "text_rewritten": False},
            "limitations": [
                "درجة التشابه ليست حكمًا قطعيًا على ترابط الفقرات.",
                "النموذج تمثيلي للسياق ولا يولّد نصًا ولا يحسم الإحالة أو المعنى المجازي.",
                "النصوص الطويلة تُقتطع إلى 256 رمزًا في هذا الإعداد لتقليل استهلاك الذاكرة.",
            ],
        }


@lru_cache(maxsize=2)
def _cached_encoder(model_dir: str):
    return ContextualArabicEncoder(model_dir=model_dir)


def analyze_contextual_cohesion(paragraphs: Iterable[str], model_dir: str | Path | None = None) -> dict:
    """Safe optional entry point: report missing model instead of breaking formatting."""
    status = model_status(model_dir)
    if not status["available"]:
        return {
            "analyzer": "multilingual_e5_context_v1",
            "status": "model_not_installed",
            "model_id": MODEL_ID,
            "missing_files": status["missing_files"],
            "model_dir": status["model_dir"],
            "setup": "شغّل download_contextual_model.py مرة واحدة على جهاز متصل، ثم استخدم النموذج محليًا.",
            "integrity": {"source_text_modified": False},
        }
    try:
        root = str(Path(model_dir) if model_dir else DEFAULT_MODEL_DIR)
        return _cached_encoder(root).analyze_paragraphs(paragraphs)
    except Exception as exc:
        return {
            "analyzer": "multilingual_e5_context_v1",
            "status": "unavailable",
            "error": str(exc),
            "integrity": {"source_text_modified": False},
        }
