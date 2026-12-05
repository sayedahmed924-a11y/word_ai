"""Single public entry point for the complete offline Word AI system.

Specialist analyzers, learned style models, feedback memories and optional
ONNX runtimes work as one pipeline. This facade does not claim that all
deterministic algorithms have been converted into one neural weight file.
"""
from __future__ import annotations
from pathlib import Path
from typing import Any, Iterable

MODEL_NAME = "Word AI Arabic Document Intelligence"
MODEL_VERSION = "1.0.0"
PIPELINE_COMPONENTS = (
    "document_intelligence", "formal_document_intelligence", "structure_understanding", "arabic_linguistics",
    "article_intelligence", "article_semantics", "arabic_word_sense",
    "arabic_reference_resolution", "arabic_content_understanding",
    "arabic_syntax_analysis", "arabic_semantic_map", "document_structure",
    "contextual_semantics", "idea_analysis", "arabic_figurative_language",
    "formatting_decisions", "semantic_learning", "semantic_onnx_runtime",
    "arabic_paragraph_onnx_runtime", "teacher_student_training", "style_learning", "neural_style",
    "style_recommender", "feedback_learning", "semantic_format_feedback",
    "quality_assessment", "auto_format_repair", "smart_engine", "hybrid_engine",
)

class WordAIModel:
    """One stable API for analysis, formatting, training and user feedback."""
    def __init__(self, *, style_library_path: str | Path | None = None,
                 feedback_profile: str = "auto") -> None:
        self.style_library_path = Path(style_library_path) if style_library_path else None
        self.feedback_profile = str(feedback_profile or "auto").strip() or "auto"

    def info(self) -> dict[str, Any]:
        from hybrid_engine import engine_status
        available = [name for name in PIPELINE_COMPONENTS if _module_available(name)]
        return {
            "name": MODEL_NAME, "version": MODEL_VERSION,
            "architecture": "unified_hybrid_pipeline", "offline": True,
            "single_entry_point": True, "components": list(PIPELINE_COMPONENTS),
            "available_components": available,
            "missing_components": [n for n in PIPELINE_COMPONENTS if n not in available],
            "engine_status": engine_status(), "neural_weights_are_unified": False,
            "note": "الخوارزميات والنماذج المتخصصة تعمل عبر واجهة موحدة؛ تحويلها إلى أوزان عصبية واحدة يحتاج تدريبًا ودمجًا مستقلين.",
        }

    def analyze_text(self, paragraphs: Iterable[str], *,
                     tables: Iterable[list[list[str]]] | None = None) -> dict[str, Any]:
        from article_intelligence import analyze_article_paragraphs
        result = analyze_article_paragraphs(list(paragraphs), tables=tables)
        result["word_ai_model"] = {"name": MODEL_NAME, "version": MODEL_VERSION,
                                   "pipeline": "unified_hybrid_pipeline"}
        return result


    def analyze_formal_text(self, paragraphs: Iterable[str]) -> dict[str, Any]:
        """Classify official Arabic document type and paragraph roles conservatively."""
        from formal_document_intelligence import analyze_formal_document
        return analyze_formal_document(paragraphs)

    def analyze_formal_docx(self, source: str | Path) -> dict[str, Any]:
        """Analyze top-level DOCX paragraphs as an official Arabic document."""
        from training_library.docx_teacher_workflow import extract_docx_paragraphs
        return self.analyze_formal_text(extract_docx_paragraphs(source))

    def analyze_docx(self, source: str | Path) -> dict[str, Any]:
        from article_intelligence import analyze_docx
        result = analyze_docx(source)
        result["word_ai_model"] = {"name": MODEL_NAME, "version": MODEL_VERSION,
                                   "pipeline": "unified_hybrid_pipeline"}
        return result

    def format_docx(self, source: str | Path, destination: str | Path, *,
                    style_profile: str = "auto", rtl: bool = True,
                    format_tables: bool = True,
                    require_content_preservation: bool = True) -> dict[str, Any]:
        from hybrid_engine import format_document
        return format_document(
            source, destination, style_profile=style_profile, rtl=rtl,
            format_tables=format_tables, convert_to_tables=False,
            style_library_path=self.style_library_path,
            require_content_preservation=require_content_preservation,
        )

    def learn_from_examples(self, paths: Iterable[str | Path], *,
                            profile_name: str, document_type: str | None = None,
                            progress_callback=None) -> dict[str, Any]:
        from hybrid_engine import train_from_examples
        return train_from_examples(
            list(paths), profile_name=profile_name, document_type=document_type,
            library_path=self.style_library_path, progress_callback=progress_callback,
        )

    def propose_teacher_training(self, paragraphs: Iterable[str], *, min_confidence: float = 0.88) -> dict[str, Any]:
        """Ask the AI teacher for conservative labels; proposals are not auto-trained."""
        from teacher_student_training import propose_teacher_labels
        return propose_teacher_labels(paragraphs, min_confidence=min_confidence)

    def approve_teacher_training(self, paragraphs: Iterable[str], approved_ids: Iterable[str], *,
                                 feedback_path: str | Path | None = None,
                                 min_confidence: float = 0.88) -> dict[str, Any]:
        """Persist only explicitly approved teacher labels as local hashed feedback."""
        from teacher_student_training import approve_teacher_labels
        return approve_teacher_labels(
            paragraphs, approved_ids, feedback_path=feedback_path,
            min_confidence=min_confidence,
        )

    def create_docx_training_review(self, source: str | Path, output: str | Path, *, min_confidence: float = 0.88) -> dict[str, Any]:
        """Create a local human-review file from a real DOCX document."""
        from training_library.docx_teacher_workflow import create_review
        return create_review(source, output, min_confidence=min_confidence)

    def approve_docx_training_review(self, source: str | Path, review_file: str | Path,
                                     approved_ids: Iterable[str], *,
                                     feedback_path: str | Path | None = None) -> dict[str, Any]:
        """Save only explicitly approved proposals from the current DOCX."""
        from training_library.docx_teacher_workflow import approve_review
        return approve_review(
            source, review_file, list(approved_ids), feedback_path=feedback_path
        )

    def remember(self, *, kind: str, accepted: bool, profile_name: str | None = None,
                 role: str | None = None, text: str = "", previous: str = "",
                 following: str = "", corrections=None, style_snapshot=None) -> dict[str, Any]:
        profile = str(profile_name or self.feedback_profile).strip() or "auto"
        category = str(kind or "").strip().lower()
        if category == "structure":
            from structure_understanding import record_role_correction
            if not role: raise ValueError("يجب تحديد الدور البنيوي للتصحيح.")
            return record_role_correction(text, role, previous=previous, following=following)
        if category == "semantic":
            from semantic_format_feedback import record_semantic_feedback
            if not role: raise ValueError("يجب تحديد الدور الدلالي للتصحيح.")
            return record_semantic_feedback(profile, role, bool(accepted))
        if category == "visual":
            from feedback_learning import record_format_feedback
            return record_format_feedback(profile_name=profile, accepted=bool(accepted),
                corrections=corrections or [], style_snapshot=style_snapshot or {})
        raise ValueError("نوع التعلم يجب أن يكون structure أو semantic أو visual.")

    def run(self, source: str | Path, destination: str | Path | None = None, *,
            style_profile: str = "auto") -> dict[str, Any]:
        analysis = self.analyze_docx(source)
        if destination is None: return {"analysis": analysis, "formatted": False}
        formatting = self.format_docx(source, destination, style_profile=style_profile)
        return {"analysis": analysis, "formatting": formatting, "formatted": True}


def _module_available(name: str) -> bool:
    try:
        from importlib.util import find_spec
        return find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def load_model(**kwargs: Any) -> WordAIModel:
    """Create the unified offline model interface without eagerly loading ONNX."""
    return WordAIModel(**kwargs)
