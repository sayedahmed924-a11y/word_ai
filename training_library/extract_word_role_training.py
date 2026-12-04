"""Extract privacy-preserving paragraph-role labels from formatted DOCX samples."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document
from structure_understanding import _hashed_features

VALID = {
    "title", "heading", "paragraph", "bullet_item", "numbered_item",
    "list_item", "implicit_list_item", "table_candidate",
    "table_row_candidate", "caption", "quote",
}

def style_role(paragraph, index):
    style = paragraph.style
    name = ((style.name if style else "") or "").casefold().replace("_", " ")
    style_id = ((style.style_id if style else "") or "").casefold().replace("_", "")
    text = (paragraph.text or "").strip()
    if not text:
        return None
    if "caption" in name or "caption" in style_id:
        return "caption"
    if "quote" in name or "quote" in style_id:
        return "quote"
    if "list bullet" in name or "listbullet" in style_id:
        return "bullet_item"
    if "list number" in name or "listnumber" in style_id:
        return "numbered_item"
    if name == "title" or style_id == "title":
        return "title"
    if name == "subtitle" or style_id == "subtitle":
        return "heading"
    if "heading" in name or "heading" in style_id:
        return "heading"
    if index == 0:
        return "title"
    runs = [run for run in paragraph.runs if run.text.strip()]
    if len(text.split()) <= 8 and runs and all(run.bold for run in runs):
        return "heading"
    return "paragraph"

def make_example(role, text, previous="", following=""):
    target = _hashed_features(text)
    if not target:
        return None
    return {
        "features": target,
        "previous_features": _hashed_features(previous),
        "following_features": _hashed_features(following),
        "role": role,
        "synthetic": True,
        "source": "formatted_docx_training_library",
    }

def extract(docx_path):
    doc = Document(str(docx_path))
    paragraphs = [p for p in doc.paragraphs if (p.text or "").strip()]
    examples = []
    for index, paragraph in enumerate(paragraphs):
        role = style_role(paragraph, index)
        if role in VALID:
            item = make_example(
                role, paragraph.text,
                paragraphs[index - 1].text if index else "",
                paragraphs[index + 1].text if index + 1 < len(paragraphs) else "",
            )
            if item:
                examples.append(item)

    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            joined = " | ".join(value for value in cells if value)
            if joined:
                rows.append(joined)
        for index, row_text in enumerate(rows):
            role = "table_candidate" if index == 0 else "table_row_candidate"
            item = make_example(
                role, row_text,
                rows[index - 1] if index else "",
                rows[index + 1] if index + 1 < len(rows) else "",
            )
            if item:
                examples.append(item)
    return examples

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="training_library/generated/word")
    parser.add_argument("--output", default="training_library/generated/paragraph_role_feedback.json")
    parser.add_argument("--append", action="store_true")
    args = parser.parse_args()
    folder = Path(args.input_dir)
    files = sorted(folder.glob("*.docx"))
    if not files:
        raise SystemExit("لم يتم العثور على ملفات DOCX داخل: " + str(folder))
    examples = []
    for path in files:
        examples.extend(extract(path))
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    if args.append and target.exists():
        existing = json.loads(target.read_text(encoding="utf-8"))
        examples = list(existing.get("examples", [])) + examples
    unique, seen = [], set()
    for item in examples:
        signature = (item["role"], tuple(item["features"]),
                     tuple(item["previous_features"]), tuple(item["following_features"]))
        if signature not in seen:
            seen.add(signature)
            unique.append(item)
    payload = {
        "version": 1,
        "dataset_type": "synthetic_formatted_docx_role_labels",
        "source_documents": len(files),
        "examples": unique,
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = {}
    for item in unique:
        counts[item["role"]] = counts.get(item["role"], 0) + 1
    print("ملفات Word المفحوصة:", len(files))
    print("أمثلة الفقرات المستخرجة:", len(unique))
    print("توزيع الأدوار:", json.dumps(counts, ensure_ascii=False))
    print("ملف التدريب:", target)
    print("لم يتم حفظ النصوص الأصلية؛ تم حفظ بصمات رقمية فقط.")

if __name__ == "__main__":
    main()
