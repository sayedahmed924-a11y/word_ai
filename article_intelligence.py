"""Arabic article intelligence for offline Word formatting.

Explainable, conservative paragraph-role analysis for Arabic articles and reports.
It analyzes structure and suggests visual treatment; it never rewrites source text.
This is a deterministic v1 layer, not a claim of human-level language understanding.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Iterable

_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_WORD = re.compile(r"[\u0600-\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_BULLET = re.compile(r"^\s*[•●▪◦‣⁃*–—-]\s+")
_NUMBERED = re.compile(r"^\s*(?:[0-9٠-٩]{1,3}[.)、-]|(?:اولا|أولا|ثانيا|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا|تاسعا|عاشرا))\s*")
_SECTION = re.compile(r"^\s*(?:الباب|الفصل|القسم|المبحث|المطلب|المادة|الجزء|الملحق)\s+[0-9٠-٩IVXivx.-]*", re.I)
_CAPTION = re.compile(r"^\s*(?:شكل|جدول|صورة|رسم|مخطط)\s*(?:رقم)?\s*[0-9٠-٩]+", re.I)
_REFERENCE = re.compile(r"^\s*(?:المراجع|المصادر|المصدر|references|bibliography)\s*[:：]?\s*$", re.I)
_URL = re.compile(r"(?:https?://|www\.)", re.I)
_QUOTE = re.compile(r"^[«“\"].+[»”\"]$")
_SENTENCE_END = re.compile(r"[.!؟؛؟]\s*$")

def normalize_arabic(value: str) -> str:
    text = str(value or "").casefold().strip()
    text = _DIACRITICS.sub("", text)
    text = text.translate(str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي"}))
    return re.sub(r"\s+", " ", text)

def _words(text: str) -> list[str]:
    return _WORD.findall(normalize_arabic(text))

def _style(role: str, level: int | None = None) -> dict:
    """Return compact, renderer-neutral visual tokens."""
    styles = {
        "title": {"kind":"display", "size":"very_large", "weight":"bold", "color":"primary", "align":"center", "space_before":"large", "space_after":"medium"},
        "subtitle": {"kind":"subtitle", "size":"large", "weight":"medium", "color":"muted", "align":"center", "space_after":"large"},
        "section_heading": {"kind":"heading", "size":"large", "weight":"bold", "color":"primary", "align":"right", "border":"bottom_accent", "keep_with_next":True},
        "subheading": {"kind":"heading", "size":"medium", "weight":"bold", "color":"accent", "align":"right", "keep_with_next":True},
        "intro": {"kind":"lead", "size":"medium", "weight":"medium", "color":"body", "align":"justify", "space_after":"medium"},
        "body": {"kind":"body", "size":"normal", "weight":"normal", "color":"body", "align":"justify", "line_spacing":"comfortable"},
        "list_intro": {"kind":"lead_in", "size":"normal", "weight":"bold", "color":"body", "align":"right", "keep_with_next":True},
        "list_item": {"kind":"list", "size":"normal", "weight":"normal", "color":"body", "align":"right", "indent":"hanging"},
        "quote": {"kind":"quotation", "size":"normal", "weight":"normal", "color":"muted", "align":"justify", "border":"right_accent", "indent":"both"},
        "callout": {"kind":"callout", "size":"normal", "weight":"medium", "color":"accent", "background":"soft_accent", "border":"right_accent"},
        "conclusion": {"kind":"conclusion", "size":"normal", "weight":"medium", "color":"body", "background":"soft_neutral", "border":"right_primary"},
        "caption": {"kind":"caption", "size":"small", "weight":"normal", "color":"muted", "align":"center"},
        "reference": {"kind":"reference", "size":"small", "weight":"normal", "color":"muted", "align":"right", "hanging_indent":True},
        "metadata": {"kind":"metadata", "size":"small", "weight":"medium", "color":"muted", "align":"right"},
        "paragraph": {"kind":"body", "size":"normal", "weight":"normal", "color":"body", "align":"justify"},
    }
    return dict(styles.get(role, styles["paragraph"]))

def _classify(text: str, index: int, nonempty_index: int, total: int,
              previous: str, following: str, previous_role: str | None) -> dict:
    raw = str(text or "").strip()
    norm = normalize_arabic(raw)
    words = _words(raw)
    count = len(words)
    if not raw:
        return {"role":"blank", "confidence":1.0, "reason":"فقرة فارغة"}
    if _CAPTION.match(raw):
        return {"role":"caption", "confidence":0.99, "reason":"بادئة تسمية شكل أو جدول"}
    if _REFERENCE.match(raw):
        return {"role":"section_heading", "confidence":0.99, "reason":"عنوان قسم المراجع"}
    if _URL.search(raw) or re.match(r"^\s*(?:\[\d+\]|\d+[.)])\s*.+(?:19|20)\d{2}", raw):
        return {"role":"reference", "confidence":0.88, "reason":"صيغة مرجع أو رابط"}
    if _BULLET.match(raw) or _NUMBERED.match(raw):
        return {"role":"list_item", "confidence":0.99, "reason":"علامة تعداد أو ترقيم صريحة"}
    if _QUOTE.match(raw) or (raw.startswith(("قال ", "قالت ", "يقول ", "ورد في ")) and count >= 7):
        return {"role":"quote", "confidence":0.84, "reason":"صياغة اقتباس ظاهرة"}
    if _SECTION.match(raw):
        return {"role":"section_heading", "confidence":0.98, "reason":"بادئة تقسيم بنيوي"}
    if (raw.endswith(("؟", "?")) or raw.startswith(("كيف ", "لماذا ", "متى ", "أين ", "اين "))) and count <= 11:
        return {"role":"subheading", "confidence":0.80, "reason":"سؤال قصير يصلح عنوانًا فرعيًا"}
    if count <= 11 and len(raw) <= 105 and not _SENTENCE_END.search(raw):
        if raw.endswith(("؟", "?")) and count <= 9:
            return {"role":"subheading", "confidence":0.77, "reason":"سؤال قصير يصلح عنوانًا فرعيًا"}
        if raw.endswith((":", "：")) and count <= 12:
            return {"role":"list_intro", "confidence":0.86, "reason":"مقدمة قصيرة يتبعها غالبًا تعداد"}
        if nonempty_index == 0:
            return {"role":"title", "confidence":0.78, "reason":"أول فقرة قصيرة مرشحة لعنوان المقال"}
        if previous_role == "title" and count <= 14:
            return {"role":"subtitle", "confidence":0.73, "reason":"فقرة قصيرة تلي العنوان مباشرة"}
        if norm in {"مقدمة","تمهيد","الخاتمة","النتائج","التوصيات","ملخص","الملخص","اهداف المقال","اولا","ثانيا","ثالثا"}:
            return {"role":"section_heading", "confidence":0.94, "reason":"عنوان قسم معروف"}
        if count <= 7:
            return {"role":"subheading", "confidence":0.68, "reason":"عبارة قصيرة مستقلة؛ تحتاج مراجعة السياق"}
    if any(x in norm for x in ("خلاصة القول", "وفي الختام", "ختاما", "نستنتج مما سبق", "وبناء على ما تقدم")):
        return {"role":"conclusion", "confidence":0.91, "reason":"مؤشر لغوي على الخاتمة"}
    if any(x in norm for x in ("تنبيه:", "ملاحظة:", "هام:", "تحذير:", "ملحوظة:")):
        return {"role":"callout", "confidence":0.93, "reason":"مؤشر تنبيه أو ملاحظة"}
    if nonempty_index == 1 and count >= 12:
        return {"role":"intro", "confidence":0.69, "reason":"فقرة افتتاحية طويلة بعد العنوان"}
    if previous_role == "list_intro" and count <= 18:
        return {"role":"list_item", "confidence":0.61, "reason":"فقرة تالية لمقدمة تعداد؛ تحقق من كونها عنصر قائمة"}
    if count >= 5 and (_SENTENCE_END.search(raw) or count >= 12):
        return {"role":"body", "confidence":0.91, "reason":"فقرة تفسيرية مكتملة"}
    if count <= 4 and re.search(r"[0-9٠-٩]", raw):
        return {"role":"metadata", "confidence":0.76, "reason":"بيانات قصيرة تتضمن أرقامًا"}
    return {"role":"paragraph", "confidence":0.62, "reason":"تصنيف محافظ؛ لا توجد إشارة كافية"}

def analyze_article_paragraphs(paragraphs: Iterable[str], tables: Iterable[list[list[str]]] | None = None) -> dict:
    """Analyze paragraph roles and article hierarchy without changing any text."""
    texts = [str(p or "") for p in paragraphs]
    nonempty_positions = [i for i, value in enumerate(texts) if value.strip()]
    nonempty_lookup = {position: ordinal for ordinal, position in enumerate(nonempty_positions)}
    results = []
    previous_role = None
    for index, raw in enumerate(texts):
        ordinal = nonempty_lookup.get(index, -1)
        previous = texts[index-1] if index else ""
        following = texts[index+1] if index+1 < len(texts) else ""
        item = _classify(raw, index, ordinal, len(nonempty_positions), previous, following, previous_role)
        if raw.strip():
            previous_role = item["role"]
        results.append({
            "index": index,
            "text": raw,
            **item,
            "style": _style(item["role"]),
        })
    from arabic_content_understanding import analyze_arabic_content
    from arabic_syntax_analysis import analyze_sentence_syntax, analyze_discourse_flow
    content_understanding = analyze_arabic_content(texts)
    syntax_sentences = content_understanding.get("sentences", [])
    syntax_analysis = [analyze_sentence_syntax(row["text"]) for row in syntax_sentences]
    discourse_flow = analyze_discourse_flow([row["text"] for row in syntax_sentences])
    from article_semantics import analyze_article_context
    from arabic_word_sense import analyze_word_senses
    from arabic_reference_resolution import analyze_arabic_references
    from contextual_semantics import analyze_contextual_cohesion
    joined_text = " ".join(texts)
    context_analysis = analyze_article_context(texts)
    word_sense_analysis = analyze_word_senses(joined_text)
    reference_analysis = analyze_arabic_references(joined_text)
    contextual_model_analysis = analyze_contextual_cohesion(texts)
    from idea_analysis import analyze_main_and_supporting_ideas
    idea_analysis = analyze_main_and_supporting_ideas(texts, contextual_model_analysis)
    from arabic_figurative_language import analyze_arabic_figurative_language
    figurative_analysis = analyze_arabic_figurative_language(texts)
    from arabic_semantic_map import build_semantic_map
    semantic_map = build_semantic_map(texts, content_understanding, context_analysis,
        word_sense_analysis, reference_analysis, discourse_flow, tables)
    from document_structure import analyze_document_structure
    document_structure = analyze_document_structure(results)
    from formatting_decisions import build_formatting_plan
    formatting_plan = build_formatting_plan(
        {"paragraphs": results, "figurative_analysis": figurative_analysis},
        content_understanding=content_understanding,
        table_analysis=semantic_map.get("table_analysis", {}),
    )
    counts = Counter(item["role"] for item in results)
    meaningful = [item for item in results if item["role"] not in {"blank", "metadata"}]
    low_confidence = [item["index"] for item in meaningful if item["confidence"] < 0.70]
    long_paragraphs = [item["index"] for item in results if item["role"] in {"body","paragraph","intro"} and len(item["text"]) > 900]
    heading_count = counts["title"] + counts["section_heading"] + counts["subheading"]
    score = 100
    if meaningful and not counts["title"]:
        score -= 12
    if len(meaningful) >= 5 and heading_count == 0:
        score -= 18
    if len(low_confidence) > max(2, len(meaningful)//3):
        score -= 12
    if long_paragraphs:
        score -= min(18, len(long_paragraphs)*6)
    score = max(0, min(100, score))
    warnings = []
    if meaningful and not counts["title"]:
        warnings.append("لم يُكتشف عنوان رئيسي واضح؛ راجع أول فقرة.")
    if low_confidence:
        warnings.append("توجد فقرات منخفضة الثقة تحتاج مراجعة قبل تطبيق تنسيق خاص.")
    if long_paragraphs:
        warnings.append("توجد فقرات طويلة؛ يمكن تحسين القراءة بتقسيمها يدويًا دون حذف النص.")
    return {
        "analyzer":"arabic_article_intelligence_v1",
        "paragraph_count":len(texts),
        "nonempty_count":len(nonempty_positions),
        "role_counts":dict(counts),
        "paragraphs":results,
        "context_analysis":context_analysis,
        "content_understanding":content_understanding,
        "syntax_analysis":syntax_analysis,
        "discourse_flow":discourse_flow,
        "semantic_map":semantic_map,
        "document_structure":document_structure,
        "word_sense_analysis":word_sense_analysis,
        "reference_analysis":reference_analysis,
        "contextual_model_analysis":contextual_model_analysis,
        "idea_analysis":idea_analysis,
        "figurative_analysis":figurative_analysis,
        "formatting_plan":formatting_plan,
        "quality": {
            "structure_score":score,
            "low_confidence_indices":low_confidence,
            "long_paragraph_indices":long_paragraphs,
            "warnings":warnings,
        },
        "integrity": {"source_text_modified":False, "text_rewritten":False},
    }

def analyze_docx(path: str | Path) -> dict:
    """Read paragraph text from a DOCX and return an explainable article analysis."""
    from docx import Document
    document = Document(str(path))
    table_data = [[[cell.text for cell in row.cells] for row in table.rows] for table in document.tables]
    result = analyze_article_paragraphs((paragraph.text for paragraph in document.paragraphs), tables=table_data)
    result["source"] = {"format":"docx", "table_count":len(document.tables)}
    return result
