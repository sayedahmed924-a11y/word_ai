"""Local-only HTTP bridge for the HTML interface (no cloud/network dependency)."""
from __future__ import annotations
import os
import re
import tempfile
import uuid
from pathlib import Path
from flask import Flask, jsonify, request, send_file, send_from_directory
from hybrid_engine import engine_status, format_document, train_from_examples
from word_ai_model import load_model

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "web_workspace"
UPLOADS = WORK / "uploads"
OUTPUTS = WORK / "outputs"
MODELS = ROOT / "models"
LIBRARY = WORK / "style_library.json"
for folder in (UPLOADS, OUTPUTS, MODELS):
    folder.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024

@app.get("/")
def home():
    return send_from_directory(ROOT / "web", "index.html")

@app.get("/api/status")
def status():
    return jsonify({"ok": True, "engines": engine_status()})

@app.get("/api/model/info")
def unified_model_info_api():
    """Expose the single unified offline model facade and component inventory."""
    try:
        return jsonify({"ok": True, "model": load_model(style_library_path=LIBRARY).info()})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

def save_upload(file, allowed):
    if not file or not file.filename:
        raise ValueError("لم يتم اختيار ملف.")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed:
        raise ValueError("امتداد الملف غير مدعوم.")
    fd, name = tempfile.mkstemp(prefix="wordai_", suffix=suffix, dir=UPLOADS)
    os.close(fd)
    file.save(name)
    return Path(name)

@app.get("/api/structure/learning")
def structure_learning_api():
    """Return aggregate local correction-learning statistics only."""
    try:
        from structure_understanding import get_role_learning_summary
        return jsonify({"ok": True, "learning": get_role_learning_summary()})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/structure/preview")
def structure_preview_api():
    """Analyze paragraph roles in a DOCX locally for user review."""
    try:
        source = save_upload(request.files.get("document"), {".docx"})
        from docx import Document
        from structure_understanding import classify_paragraphs
        doc = Document(str(source))
        report = classify_paragraphs(doc.paragraphs)
        rows = []
        for index, paragraph in enumerate(doc.paragraphs):
            if not paragraph.text.strip():
                continue
            info = report["paragraphs"][index]
            rows.append({"index": index, "text": paragraph.text,
                         "role": info["role"], "confidence": info["confidence"],
                         "reason": info["reason"],
                         "linguistic_analysis": info.get("linguistic_analysis", {})})
        return jsonify({"ok": True, "paragraphs": rows,
                        "linguistic_function_counts": report.get("linguistic_function_counts", {}),
                        "learned_corrections_applied": report.get("learned_corrections_applied", 0)})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/formal/analyze")
def formal_document_analyze_api():
    """Analyze official Arabic document type and paragraph roles locally."""
    try:
        source = save_upload(request.files.get("document"), {".docx"})
        report = load_model(style_library_path=LIBRARY).analyze_formal_docx(source)
        from training_library.docx_teacher_workflow import extract_docx_paragraphs
        paragraphs = extract_docx_paragraphs(source)
        for row in report.get("paragraphs", []):
            index = row.get("paragraph_index", -1)
            row["text"] = paragraphs[index] if 0 <= index < len(paragraphs) else ""
        return jsonify({"ok": True, "analysis": report})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.post("/api/official-letter/create")
def official_letter_create_api():
    """Create an editable Arabic official-letter DOCX from pasted text."""
    try:
        payload = request.get_json(silent=True) or {}
        from official_letter_generator import create_official_letter
        text = payload.get("text", "")
        title = payload.get("title") or "خطاب رسمي"
        output = OUTPUTS / ("official_letter_" + uuid.uuid4().hex[:12] + ".docx")
        report = create_official_letter(text, output, title=title)
        return jsonify({"ok": True, "report": report,
                        "download": "/api/download/" + output.name})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/article/analyze")
def article_analyze_api():
    """Run Arabic article/context analysis locally and return an explainable report."""
    try:
        source = save_upload(request.files.get("document"), {".docx"})
        from article_intelligence import analyze_docx
        report = analyze_docx(source)
        return jsonify({"ok": True, "analysis": report})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.post("/api/structure/feedback")
def structure_feedback_api():
    """Save one user-confirmed paragraph role correction locally."""
    try:
        payload = request.get_json(silent=True) or {}
        from structure_understanding import record_role_correction
        result = record_role_correction(
            payload.get("text", ""), payload.get("role", ""),
            previous=payload.get("previous", ""),
            following=payload.get("following", ""),
        )
        return jsonify({"ok": True, "result": result})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.get("/api/format/learning")
def format_learning_api():
    """Return aggregate learned style preferences without document data."""
    try:
        from feedback_learning import get_dimension_learning_summary
        return jsonify({"ok": True, "learning": get_dimension_learning_summary()})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/format/feedback")
def format_feedback_api():
    """Save an explicit approval or targeted visual correction."""
    try:
        payload = request.get_json(silent=True) or {}
        from feedback_learning import record_format_feedback
        result = record_format_feedback(
            profile_name=payload.get("profile_name", "auto"),
            accepted=payload.get("accepted"),
            rating=payload.get("rating"),
            corrections=payload.get("corrections", []),
            style_snapshot=payload.get("style_snapshot", {}),
        )
        return jsonify({"ok": True, "learning": result["dimension_learning"],
                        "profile_feedback": result})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/semantic-format/feedback")
def semantic_format_feedback_api():
    """Remember approval/rejection for one semantic formatting role."""
    try:
        payload = request.get_json(silent=True) or {}
        from semantic_format_feedback import record_semantic_feedback
        result = record_semantic_feedback(
            payload.get("profile_name", "auto"),
            payload.get("role", ""),
            payload.get("accepted"),
        )
        return jsonify({"ok": True, "feedback": result})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/format")
def format_api():
    try:
        source = save_upload(request.files.get("document"), {".docx"})
        profile = request.form.get("profile", "auto")
        output = OUTPUTS / (source.stem + "_formatted.docx")
        report = format_document(
            source, output, style_profile=profile, rtl=True,
            format_tables=request.form.get("tables", "true") == "true",
            convert_to_tables=False, style_library_path=LIBRARY,
            tiny_color_db_path=WORK / "tiny_color_ai.json",
        )
        return jsonify({"ok": True, "report": report, "download": "/api/download/" + output.name})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.post("/api/train")
def train_api():
    saved = []
    try:
        files = request.files.getlist("examples")
        for item in files:
            saved.append(save_upload(item, {".docx", ".html", ".htm"}))
        profile_name = request.form.get("name", "my_style")
        result = train_from_examples(
            saved, profile_name,
            document_type=request.form.get("type") or None,
            library_path=LIBRARY,
        )
        model_info = None
        if result.get("neural_training", {}).get("available") and result.get("neural_model"):
            try:
                from onnx_style_export import export_quantized_model, safe_model_name
                model_file = MODELS / (safe_model_name(profile_name) + "_quantized.onnx")
                model_info = export_quantized_model(result["neural_model"], model_file)
                model_info["download"] = "/api/model/" + model_file.name
            except Exception as export_error:
                model_info = {"available": False, "message": str(export_error)}

        # Export the separately trained Arabic text classifier, when labeled examples suffice.
        semantic_info = None
        if result.get("semantic_training", {}).get("available") and result.get("semantic_model"):
            try:
                from semantic_onnx_export import export_semantic_onnx
                safe_semantic_name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(profile_name)).strip("_")[:64] or "word_ai_style"
                semantic_file = MODELS / (safe_semantic_name + "_arabic_semantic_int8.onnx")
                semantic_info = export_semantic_onnx({
                    "available": True,
                    "labels": result["semantic_training"]["labels"],
                    "model": result["semantic_model"],
                }, semantic_file)
                semantic_info["download"] = "/api/model/" + semantic_file.name
            except Exception as export_error:
                semantic_info = {"available": False, "message": str(export_error)}
        return jsonify({"ok": True, "result": result, "onnx_model": model_info,
                        "arabic_semantic_model": semantic_info})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.get("/api/model/<name>")
def download_model(name):
    safe = Path(name).name
    target = MODELS / safe
    if not target.is_file() or target.suffix.lower() != ".onnx":
        return jsonify({"ok": False, "error": "نموذج ONNX غير موجود."}), 404
    return send_file(target, as_attachment=True, download_name=safe)

@app.get("/api/download/<name>")
def download(name):
    safe = Path(name).name
    target = OUTPUTS / safe
    if not target.is_file() or target.suffix.lower() != ".docx":
        return jsonify({"ok": False, "error": "الملف غير موجود."}), 404
    return send_file(target, as_attachment=True, download_name=safe)

if __name__ == "__main__":
    # Bind only to localhost: not exposed to the LAN or internet.
    app.run(host="127.0.0.1", port=8765, debug=False)
