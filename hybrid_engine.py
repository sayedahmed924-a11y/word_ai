"""Unified, offline hybrid entry point for Word AI.

This orchestration layer composes the existing rule-based formatter, learned
DOCX/HTML style library, compact neural style learner, and feedback memory.
It does not replace those engines and never asks an LLM to rewrite document text.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


class ContentIntegrityError(RuntimeError):
    """Raised only when the formatter reports that source text was not preserved."""


def engine_status() -> dict[str, Any]:
    """Return a lightweight capability report without loading optional models."""
    status = {
        "offline": True,
        "ready_without_user_training": True,
        "pretrained_arabic_profiles": True,
        "rule_formatter": False,
        "html_docx_style_learning": False,
        "neural_style_learning": False,
        "semantic_classifier": False,
        "feedback_memory": False,
        "paragraph_onnx_model_file": False,
        "style_recommender": False,
        "quality_assessment": False,
        "automatic_format_repair": False,
        "arabic_article_intelligence": False,
        "contextual_arabic_model_files": False,
        "contextual_arabic_dependencies": False,
        "optional_llm": False,
    }
    try:
        import smart_engine  # noqa: F401
        status["rule_formatter"] = True
    except Exception:
        pass
    try:
        import style_learning  # noqa: F401
        status["html_docx_style_learning"] = True
    except Exception:
        pass
    try:
        import neural_style  # noqa: F401
        status["neural_style_learning"] = True
    except Exception:
        pass
    try:
        import semantic_learning  # noqa: F401
        status["semantic_classifier"] = True
    except Exception:
        pass
    try:
        import feedback_learning  # noqa: F401
        status["feedback_memory"] = True
    except Exception:
        pass
    root = Path(__file__).resolve().parent
    model_path = root / "models" / "model_quantized.onnx"
    status["paragraph_onnx_model_file"] = model_path.is_file()
    status["paragraph_onnx_runtime"] = False
    if status["paragraph_onnx_model_file"]:
        try:
            from arabic_paragraph_onnx_runtime import ArabicParagraphONNX
            ArabicParagraphONNX(model_path)
            status["paragraph_onnx_runtime"] = True
        except Exception:
            # Keep the core formatter available if the optional model cannot load.
            pass
    for module_name, key in (("style_recommender", "style_recommender"),
                             ("quality_assessment", "quality_assessment"),
                             ("auto_format_repair", "automatic_format_repair")):
        try:
            __import__(module_name)
            status[key] = True
        except Exception:
            pass
    try:
        from contextual_semantics import model_status
        contextual_status = model_status()
        status["contextual_arabic_model_files"] = contextual_status["available"]
        if contextual_status["available"]:
            import onnxruntime  # noqa: F401
            from tokenizers import Tokenizer  # noqa: F401
            status["contextual_arabic_dependencies"] = True
    except Exception:
        pass
    try:
        import article_intelligence  # noqa: F401
        status["arabic_article_intelligence"] = True
    except Exception:
        pass
    try:
        import llama_cpp  # noqa: F401
        status["optional_llm"] = True
    except Exception:
        pass
    return status


def train_from_examples(
    paths,
    profile_name: str,
    document_type: str | None = None,
    library_path: str | Path | None = None,
    progress_callback=None,
) -> dict[str, Any]:
    """Train/update a named profile from local DOCX/HTML examples.

    The existing style-learning pipeline performs feature extraction, compact
    neural style learning, and supervised semantic training where labels permit.
    """
    normalized = [str(Path(path)) for path in paths]
    if not normalized:
        raise ValueError("اختر نموذج Word أو HTML واحدًا على الأقل.")
    if not str(profile_name).strip():
        raise ValueError("اسم مكتبة التعلم مطلوب.")
    from style_learning import train_style_profile

    result = train_style_profile(
        normalized,
        str(profile_name).strip(),
        library_path=str(library_path) if library_path else None,
        document_type=document_type,
        progress_callback=progress_callback,
    )
    if not isinstance(result, dict):
        raise RuntimeError("أعاد محرك التعلم نتيجة غير متوقعة.")
    result["hybrid_pipeline"] = {
        "style_examples": len(normalized),
        "neural_style": bool(result.get("neural_training", {}).get("available")),
        "semantic_classifier": bool(result.get("semantic_training", {}).get("available")),
        "offline": True,
    }
    return result


def format_document(
    source,
    destination,
    *,
    style_profile: str = "auto",
    rtl: bool = True,
    format_tables: bool = True,
    convert_to_tables: bool = False,
    style_library_path=None,
    tiny_color_db_path=None,
    require_content_preservation: bool = True,
) -> dict[str, Any]:
    """Format DOCX through the existing hybrid pipeline and verify text integrity.

    Table conversion is deliberately disabled by default because it changes
    document structure; the default operation changes presentation only.
    """
    source_path = Path(source)
    destination_path = Path(destination)
    if source_path.suffix.lower() != ".docx":
        raise ValueError("المدخل يجب أن يكون ملف DOCX.")
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("يجب حفظ الناتج في ملف جديد وعدم استبدال الأصل.")

    from smart_engine import format_smart_document

    report = format_smart_document(
        source_path,
        destination_path,
        rtl=rtl,
        format_tables=format_tables,
        convert_to_tables=convert_to_tables,
        style_profile=style_profile,
        style_library_path=str(style_library_path) if style_library_path else None,
        tiny_color_db_path=str(tiny_color_db_path) if tiny_color_db_path else None,
    )
    if not isinstance(report, dict):
        raise RuntimeError("لم يُرجع محرك التنسيق تقريرًا صالحًا.")
    report["hybrid_engine"] = {
        "version": 5,
        "specialization": "End-to-end Arabic/English Word formatting intelligence: document understanding, adaptive style selection, formatting, repair, quality evaluation, and feedback learning",
        "style_profile_requested": style_profile,
        "offline": True,
        "content_preservation_required": bool(require_content_preservation),
        "article_intelligence": report.get("article_intelligence", {}),
    }
    if require_content_preservation and report.get("content_verified") is not True:
        report.setdefault("warnings", []).append(
            "تعذر تأكيد تطابق النص مع المصدر؛ لا تعتمد الملف قبل المقارنة اليدوية."
        )
    return report


def record_feedback(profile_name: str, accepted: bool, style_snapshot: dict, corrections=None):
    """Store only approved visual style values; feedback module excludes document text."""
    from feedback_learning import record_format_feedback

    return record_format_feedback(
        profile_name=profile_name,
        accepted=bool(accepted),
        corrections=corrections,
        style_snapshot=style_snapshot,
    )
