"""Local-only HTTP bridge for the HTML interface (no cloud/network dependency)."""
from __future__ import annotations
import os
import tempfile
from pathlib import Path
from flask import Flask, jsonify, request, send_file, send_from_directory
from hybrid_engine import engine_status, format_document, train_from_examples

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "web_workspace"
UPLOADS = WORK / "uploads"
OUTPUTS = WORK / "outputs"
LIBRARY = WORK / "style_library.json"
for folder in (UPLOADS, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024

@app.get("/")
def home():
    return send_from_directory(ROOT / "web", "index.html")

@app.get("/api/status")
def status():
    return jsonify({"ok": True, "engines": engine_status()})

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
        result = train_from_examples(
            saved, request.form.get("name", "my_style"),
            document_type=request.form.get("type") or None,
            library_path=LIBRARY,
        )
        return jsonify({"ok": True, "result": result})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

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
