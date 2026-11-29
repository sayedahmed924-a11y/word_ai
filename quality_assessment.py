"""Lightweight, offline quality checks for formatted Word documents."""
from __future__ import annotations

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


def _paragraph_has_rtl(paragraph):
    try:
        p_pr = paragraph._p.pPr
        return p_pr is not None and p_pr.find(qn("w:bidi")) is not None
    except Exception:
        return False


def _run_size(run, paragraph):
    if run.font.size is not None:
        return run.font.size.pt
    try:
        inherited = paragraph.style.font.size
        return inherited.pt if inherited is not None else None
    except Exception:
        return None


def evaluate_format_quality(document, profile, rtl=True):
    """Score the in-memory formatted DOCX and return actionable, explainable checks.

    This runs before saving, uses no network/model downloads, and never edits content.
    """
    recommendations = []
    checks = []
    nonempty = [p for p in document.paragraphs if (p.text or "").strip()]
    text_cells = [
        cell for table in document.tables for row in table.rows
        for cell in row.cells if (cell.text or "").strip()
    ]
    has_content = bool(nonempty or text_cells)
    checks.append(("المحتوى", 1.0 if has_content else 0.0, 18.0))
    if not has_content:
        recommendations.append({
            "severity": "critical",
            "title": "المستند لا يحتوي على نص واضح",
            "detail": "راجع الملف الأصلي قبل اعتماد أي تنسيق."
        })

    if nonempty:
        title = nonempty[0]
        title_runs = [run for run in title.runs if run.text.strip()]
        title_size = max(
            (_run_size(run, title) or 0 for run in title_runs),
            default=0
        )
        expected_title = float(profile.get("title_size", 18))
        title_ok = bool(title.text.strip()) and (
            title_size == 0 or title_size >= expected_title * 0.85
        )
        checks.append(("العنوان الرئيسي", 1.0 if title_ok else 0.35, 10.0))
        if not title_ok:
            recommendations.append({
                "severity": "medium",
                "title": "راجع تنسيق العنوان الرئيسي",
                "detail": f"الحجم المتوقع قرابة {expected_title:g} نقطة؛ تحقق من وضوح العنوان وتميّزه."
            })

    body_paragraphs = nonempty[1:] if len(nonempty) > 1 else nonempty
    expected_body = float(profile.get("font_size", 11))
    body_sizes = [
        _run_size(run, paragraph)
        for paragraph in body_paragraphs for run in paragraph.runs
        if run.text.strip()
    ]
    body_sizes = [size for size in body_sizes if size is not None]
    if body_sizes:
        matching = sum(abs(size - expected_body) <= max(0.75, expected_body * 0.10)
                       for size in body_sizes)
        consistency = matching / len(body_sizes)
        checks.append(("اتساق أحجام الخط", consistency, 18.0))
        if consistency < 0.85:
            recommendations.append({
                "severity": "medium",
                "title": "أحجام الخط غير متسقة",
                "detail": f"{matching} من {len(body_sizes)} مقطعًا تتوافق مع الحجم المستهدف ({expected_body:g} نقطة)."
            })

    if document.sections:
        expected_margin = float(profile.get("margin", 2.0))
        margins = [
            value.cm for section in document.sections
            for value in (section.top_margin, section.bottom_margin,
                          section.left_margin, section.right_margin)
            if value is not None
        ]
        if margins:
            margin_ok = sum(abs(value - expected_margin) <= 0.15 for value in margins) / len(margins)
            checks.append(("هوامش الصفحة", margin_ok, 10.0))
            if margin_ok < 0.9:
                recommendations.append({
                    "severity": "low",
                    "title": "الهوامش تختلف عن القالب",
                    "detail": f"القالب التدريبي يستهدف {expected_margin:g} سم للهوامش."
                })

    heading_count = sum(
        "heading" in (paragraph.style.name or "").lower()
        for paragraph in nonempty
    )
    if len(nonempty) >= 8:
        heading_ok = 1.0 if heading_count else 0.45
        checks.append(("التقسيم إلى عناوين", heading_ok, 10.0))
        if not heading_count:
            recommendations.append({
                "severity": "medium",
                "title": "المستند طويل دون عناوين فرعية واضحة",
                "detail": "أضف عناوين للأقسام لتسهيل القراءة والتنقل."
            })

    if document.tables:
        shaded_headers = 0
        for table in document.tables:
            first_row = table.rows[0] if table.rows else None
            if first_row and any(
                cell._tc.tcPr is not None and
                cell._tc.tcPr.find(qn("w:shd")) is not None
                for cell in first_row.cells
            ):
                shaded_headers += 1
        table_ratio = shaded_headers / len(document.tables)
        checks.append(("تمييز رؤوس الجداول", table_ratio, 14.0))
        if table_ratio < 0.8:
            recommendations.append({
                "severity": "low",
                "title": "بعض الجداول بلا تمييز واضح للرأس",
                "detail": "راجع الصف الأول من كل جدول، وأضف لونًا أو نمطًا يميّزه عند كونه صف عناوين."
            })

    if rtl and nonempty:
        rtl_ratio = sum(_paragraph_has_rtl(p) for p in nonempty) / len(nonempty)
        checks.append(("اتجاه الفقرات العربية", rtl_ratio, 12.0))
        if rtl_ratio < 0.9:
            recommendations.append({
                "severity": "medium",
                "title": "اتجاه بعض الفقرات يحتاج مراجعة",
                "detail": "تحقق من ضبط اتجاه الفقرات العربية من اليمين إلى اليسار."
            })

    similarity = profile.get("structure_match_score")
    if similarity is not None and similarity < 0.55:
        recommendations.append({
            "severity": "low",
            "title": "لا يوجد نموذج تدريبي قريب بنيويًا",
            "detail": "تم استخدام متوسط خصائص القالب. أضف أمثلة HTML مشابهة لهذا النوع من المستندات لتحسين المطابقة."
        })

    total_weight = sum(weight for _, _, weight in checks)
    score = round(
        100 * sum(value * weight for _, value, weight in checks) / total_weight
    ) if total_weight else 0
    if not recommendations:
        recommendations.append({
            "severity": "success",
            "title": "لم تُكتشف مشكلات تنسيق أساسية",
            "detail": "اجتاز المستند الفحوصات البنيوية المتاحة. يظل الفحص البصري النهائي مهمًا."
        })

    return {
        "score": score,
        "label": "ممتاز" if score >= 90 else "جيد" if score >= 75 else "يحتاج مراجعة",
        "checks": [
            {"name": name, "score": round(value * 100), "weight": weight}
            for name, value, weight in checks
        ],
        "recommendations": recommendations,
        "template_similarity": similarity,
        "evaluated_before_save": True,
        "automatic_content_changes": False,
    }
