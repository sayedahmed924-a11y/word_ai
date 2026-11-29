"""Offline semantic understanding for Arabic/English Word and HTML documents."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
from typing import Any

try:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError:
    Document = Table = Paragraph = None

VERSION = 1
DOCUMENT_TYPES = ("تقرير إداري", "مستند شؤون طلاب", "محضر اجتماع", "كشف بيانات", "مستند مالي", "خطاب رسمي", "مستند عام")
TYPE_TERMS = {
    "تقرير إداري": ("تقرير", "ملخص تنفيذي", "النتائج", "التوصيات", "مقدمة", "خاتمة"),
    "مستند شؤون طلاب": ("شؤون الطلاب", "الطالب", "الرقم الجامعي", "الفرقة", "القسم", "القيد"),
    "محضر اجتماع": ("محضر اجتماع", "الحضور", "جدول الأعمال", "وقائع الاجتماع", "القرارات"),
    "كشف بيانات": ("كشف", "الاسم", "الرقم", "المجموع", "التقدير", "الدرجة"),
    "مستند مالي": ("رسوم", "مبلغ", "إجمالي", "مدفوع", "متبقي", "توريد", "جنيه"),
    "خطاب رسمي": ("السيد", "تحية طيبة", "نحيط سيادتكم", "الموضوع", "وتفضلوا بقبول"),
}
HEADING_TERMS = ("مقدمة", "الهدف", "الأهداف", "النطاق", "النتائج", "التوصيات", "الخاتمة", "المرفقات", "المتطلبات", "الإجراءات", "الملاحظات", "الحضور", "القرارات", "بيانات الطالب", "بيانات الرسوم", "جدول الأعمال")
FIELD_ALIASES = {
    "اسم الطالب": ("اسم الطالب", "الاسم", "student name", "name"),
    "الرقم الجامعي": ("الرقم الجامعي", "رقم الطالب", "كود الطالب", "student id", "student number"),
    "القسم": ("القسم", "الشعبة", "التخصص", "department", "major"),
    "الفرقة": ("الفرقة", "المستوى", "السنة الدراسية", "level", "year"),
    "النتيجة": ("النتيجة", "الحالة", "result", "status"),
    "المبلغ": ("المبلغ", "القيمة", "الإجمالي", "amount", "total"),
    "التاريخ": ("التاريخ", "date"),
}
NUMERIC_RE = re.compile(r"(?<!\w)[+-]?(?:\d[\d,،.]*)")
DATE_RE = re.compile(r"(?<!\d)(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}[/.-]\d{1,2})(?!\d)")
CURRENCY_RE = re.compile(r"(?:جنيه|ج\.م|EGP|USD|دولار|ريال)\s*[\d٠-٩,،.]+|[\d٠-٩,،.]+\s*(?:جنيه|ج\.م|EGP|USD|دولار|ريال)", re.I)


@dataclass
class DocumentBlock:
    index: int
    kind: str
    text: str
    role: str
    level: int | None = None
    metadata: dict[str, Any] | None = None

    def to_dict(self):
        return asdict(self)


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _normal(value: str) -> str:
    return re.sub(r"[\s:_：=ـ\-]+", "", _clean(value).casefold())


def _field_label(label: str) -> str | None:
    key = _normal(label)
    for canonical, aliases in FIELD_ALIASES.items():
        if key in {_normal(x) for x in aliases}:
            return canonical
    return None


def _paragraph_role(text: str, style_name: str = "", index: int = 0):
    s = _clean(text)
    low = s.casefold()
    style = (style_name or "").casefold()
    if not s:
        return "empty", None
    if re.search(r"(?:التوقيع|المختص|يعتمد|رئيس القسم|عميد الكلية|الاسم والتوقيع)", s):
        return "signature", None
    if re.search(r"(?:تحذير|تنبيه|ملاحظة هامة|هام جداً|ممنوع)", s):
        return "warning", None
    if re.search(r"(?:التوصية|التوصيات|يوصى|نوصي|يرجى التكرم)", s):
        return "recommendation", None
    if re.match(r"^\s*(?:[-•●▪]|\d+[.)\-]|[٠-٩]+[.)\-])\s+", s):
        return "list_item", None
    if re.match(r"^.{2,45}?[:：=]\s*\S", s):
        return "field_value", None
    if "title" in style or "عنوان" in style:
        return "title", 1
    if "heading" in style:
        match = re.search(r"([1-9])", style)
        return "heading", int(match.group(1)) if match else 2
    if len(s) <= 100 and any(low == x.casefold() for x in HEADING_TERMS):
        return "heading", 2
    if len(s) <= 85 and s.endswith((":", "：")):
        return "heading", 2
    if index == 0 and len(s) <= 120:
        return "title", 1
    return "paragraph", None


def _iter_docx_blocks(doc):
    if hasattr(doc, "iter_inner_content"):
        for item in doc.iter_inner_content():
            yield ("paragraph", item) if isinstance(item, Paragraph) else ("table", item)
    else:
        for item in doc.paragraphs:
            yield "paragraph", item
        for item in doc.tables:
            yield "table", item


def _table_text(table):
    return "\n".join(" | ".join(_clean(c.text) for c in row.cells) for row in table.rows)


def classify_document(text: str, filename: str = "", semantic_model: dict | None = None) -> dict:
    if semantic_model:
        try:
            from semantic_learning import predict_classifier
            prediction = predict_classifier(semantic_model, text)
            if prediction and prediction.get("document_type") in DOCUMENT_TYPES:
                return {"document_type": prediction["document_type"], "confidence": float(prediction.get("confidence", 0)), "method": "trained_local_classifier"}
        except (ImportError, ValueError, TypeError, KeyError):
            pass
    source = (str(filename) + "\n" + (text or "")).casefold()
    scores = {label: sum(2 if term.casefold() in str(filename).casefold() else 1 for term in terms if term.casefold() in source) for label, terms in TYPE_TERMS.items()}
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    if not total:
        return {"document_type": "مستند عام", "confidence": 0.25, "method": "fallback", "scores": scores}
    return {"document_type": best, "confidence": round(min(0.90, 0.35 + scores[best] / total * 0.55), 3), "method": "lexical_evidence", "scores": scores}


def extract_signals(text: str) -> dict:
    text = text or ""
    dates = list(dict.fromkeys(DATE_RE.findall(text)))
    currencies = list(dict.fromkeys(CURRENCY_RE.findall(text)))
    numbers = list(dict.fromkeys(NUMERIC_RE.findall(text)))
    fields = []
    for line in text.splitlines():
        match = re.match(r"^\s*(.{2,50}?)[：:=]\s*(.*?)\s*$", line)
        if match:
            label, value = match.groups()
            fields.append({"label": _clean(label), "canonical_label": _field_label(label), "value": value, "empty": not bool(value)})
    return {"dates": dates[:100], "currency_values": currencies[:100], "numeric_values": numbers[:250], "fields": fields[:250]}


def analyze_docx(source: str | Path, semantic_model: dict | None = None) -> dict:
    if Document is None:
        raise RuntimeError("python-docx is required to analyze DOCX files.")
    path = Path(source)
    doc = Document(str(path))
    blocks = []
    for index, (kind, item) in enumerate(_iter_docx_blocks(doc)):
        if kind == "paragraph":
            value = item.text or ""
            role, level = _paragraph_role(value, getattr(getattr(item, "style", None), "name", ""), index)
            blocks.append(DocumentBlock(index, kind, value, role, level))
        else:
            rows = len(item.rows)
            cols = max((len(row.cells) for row in item.rows), default=0)
            blocks.append(DocumentBlock(index, kind, _table_text(item), "data_table", metadata={"rows": rows, "columns": cols}))
    full_text = "\n".join(block.text for block in blocks)
    classification = classify_document(full_text, path.name, semantic_model)
    return {
        "version": VERSION, "source_name": path.name, "document_type": classification["document_type"],
        "classification": classification, "block_count": len(blocks), "blocks": [b.to_dict() for b in blocks],
        "role_counts": dict(Counter(b.role for b in blocks)),
        "structure": {
            "paragraph_count": sum(b.kind == "paragraph" for b in blocks),
            "table_count": sum(b.kind == "table" for b in blocks),
            "heading_count": sum(b.role in ("title", "heading") for b in blocks),
            "list_count": sum(b.role == "list_item" for b in blocks),
            "signature_count": sum(b.role == "signature" for b in blocks),
            "table_rows": sum((b.metadata or {}).get("rows", 0) for b in blocks),
        },
        "signals": extract_signals(full_text),
        "content_sha256": sha256(full_text.encode("utf-8")).hexdigest(),
        "safety": {"source_modified": False, "content_rewritten": False, "protected_values_extracted_only": True},
    }


class _HTMLStructureParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.styles = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "style":
            self.current = {"kind": "style", "text": ""}
        elif tag in ("h1", "h2", "h3", "h4", "p", "li", "th", "td", "title"):
            self.current = {"kind": tag, "text": "", "attrs": attrs}
        elif tag == "table":
            self.blocks.append({"kind": "table", "text": "", "attrs": attrs})

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"] += data

    def handle_endtag(self, tag):
        if self.current is None:
            return
        expected = self.current["kind"]
        if (expected == "style" and tag == "style") or expected == tag:
            value = _clean(self.current["text"])
            if expected == "style":
                self.styles.append(value)
            elif value:
                self.blocks.append({"kind": expected, "text": value, "attrs": self.current.get("attrs", {})})
            self.current = None


def analyze_html_template(source: str | Path) -> dict:
    path = Path(source)
    raw = path.read_text(encoding="utf-8", errors="replace")
    parser = _HTMLStructureParser()
    parser.feed(raw)
    blocks = parser.blocks
    text = "\n".join(x.get("text", "") for x in blocks)
    css = "\n".join(parser.styles)
    return {
        "version": VERSION, "source_name": path.name, "format": "html",
        "classification": classify_document(text, path.name), "tag_counts": dict(Counter(x["kind"] for x in blocks)),
        "blocks": blocks[:1000],
        "style_tokens": {
            "font_families": list(dict.fromkeys(re.findall(r"font-family\s*:\s*([^;}]+)", css, re.I)))[:30],
            "font_sizes": list(dict.fromkeys(re.findall(r"font-size\s*:\s*([^;}]+)", css, re.I)))[:30],
            "colors": list(dict.fromkeys(re.findall(r"(?:color|background(?:-color)?)\s*:\s*(#[0-9a-f]{3,8}|[a-z]+)", css, re.I)))[:50],
        },
        "structure": {"block_count": len(blocks), "heading_count": sum(x["kind"] in ("h1", "h2", "h3", "h4") for x in blocks),
                      "paragraph_count": sum(x["kind"] == "p" for x in blocks),
                      "table_cell_count": sum(x["kind"] in ("th", "td") for x in blocks)},
        "content_sha256": sha256(text.encode("utf-8")).hexdigest(),
    }


def build_format_plan(analysis: dict, style_profiles: dict | None = None) -> dict:
    kind = analysis.get("document_type", "مستند عام")
    profiles = style_profiles or {}
    return {
        "version": VERSION, "document_type": kind,
        "selected_profile": profiles.get(kind) or profiles.get("general") or profiles.get("official"),
        "block_rules": {
            "title": {"size_role": "title", "bold": True, "keep_with_next": True},
            "heading": {"size_role": "heading", "bold": True, "keep_with_next": True},
            "field_value": {"layout": "label_value", "convert_to_table": False},
            "data_table": {"header_detection": "conservative", "repeat_header": True},
            "list_item": {"preserve_marker": True}, "signature": {"keep_together": True},
            "warning": {"emphasis": "subtle"}, "recommendation": {"emphasis": "subtle"},
            "paragraph": {"size_role": "body"},
        },
        "detected_roles": analysis.get("role_counts", {}),
        "constraints": {"never_rewrite_text": True, "never_delete_blocks": True,
                        "preserve_numbers_dates_names_amounts": True, "preserve_block_order": True,
                        "preserve_tables": True, "rtl_when_arabic": True,
                        "require_review_for_ambiguous_roles": True},
    }


def compare_docx_text(source: str | Path, output: str | Path) -> dict:
    if Document is None:
        raise RuntimeError("python-docx is required.")
    def snapshot(path):
        doc = Document(str(path))
        values = []
        for kind, item in _iter_docx_blocks(doc):
            if kind == "paragraph":
                values.append(("p", item.text))
            else:
                for row in item.rows:
                    values.append(("tr", tuple(cell.text for cell in row.cells)))
        return values
    before, after = snapshot(source), snapshot(output)
    return {"preserved": before == after, "source_blocks": len(before), "output_blocks": len(after),
            "source_sha256": sha256(repr(before).encode()).hexdigest(),
            "output_sha256": sha256(repr(after).encode()).hexdigest()}
