"""Create a diverse Arabic DOCX corpus for Word-formatting specialist training.

All records are fictional. Generated files are local build artifacts, not committed
binary documents, and contain no real student or employee information.
"""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "generated"
WORD = OUT / "word"
PALETTES = [
    ("1F4E78", "DCEAF5", "4472C4"),
    ("176B5B", "E2F0EA", "2F8F78"),
    ("754B24", "F5EBDD", "B07A3F"),
    ("593B78", "EEE7F5", "8665A8"),
    ("8A3545", "F7E8EB", "B65A6A"),
    ("3E5968", "E8EFF2", "6F8997"),
]

# 12 administrative document families, each rendered in two distinct visual themes.
FAMILIES = [
    ("report", "تقرير إداري", "تقرير متابعة الأداء الإداري", "يعرض التقرير ملخص الأعمال المنفذة خلال الفترة المحددة، ويبين النتائج ومجالات التحسين.", "تمت مراجعة السجلات وتحديث مؤشرات الإنجاز والتحقق من اكتمال الإجراءات.", "يوصى بتوحيد آلية المتابعة وتحديد مسؤوليات التنفيذ ومراجعة النتائج دوريًا."),
    ("student", "شؤون الطلاب", "بيان متابعة ملف طالب افتراضي", "هذا نموذج تدريبي ببيانات افتراضية لتوضيح تنسيق المستندات الأكاديمية.", "اسم الطالب: طالب افتراضي | الرقم الجامعي: 000000 | الفرقة: الأولى", "تتم مراجعة المستندات والنتائج من واقع السجلات الرسمية قبل اعتماد أي بيان."),
    ("minutes", "محضر اجتماع", "محضر اجتماع لجنة المتابعة", "عقدت اللجنة اجتماعًا لمراجعة الأعمال والقرارات السابقة وموقف التنفيذ.", "ناقش الأعضاء الموضوعات المدرجة وحددوا الإجراءات المطلوبة والجهات المسؤولة.", "ترفع نتائج المتابعة في الاجتماع التالي لاستكمال ما يلزم."),
    ("register", "كشف بيانات", "كشف متابعة السجلات", "يستخدم الكشف لتجميع بيانات افتراضية بصورة منظمة تسهل المراجعة والمقارنة.", "تراجع الحقول الأساسية وتطابق مع المصدر قبل اعتماد الكشف.", "هذا الكشف تجريبي ولا يمثل بيانات فعلية."),
    ("finance", "مستند مالي", "بيان مالي تدريبي", "يوضح البيان عناصر المبالغ الافتراضية وحالة المراجعة المالية.", "إجمالي افتراضي: 2000 جنيه | المدفوع: 1000 جنيه | المتبقي: 1000 جنيه.", "تتم المطابقة مع الإيصالات والسجلات المالية قبل إثبات أي مبلغ."),
    ("letter", "خطاب رسمي", "خطاب بشأن استكمال المستندات", "السيد الأستاذ / المسؤول المختص\nتحية طيبة وبعد،\nنرجو التكرم بمراجعة المستندات المشار إليها واستكمال البيانات المطلوبة.", "يرجى موافاة الإدارة بما يفيد إتمام المراجعة وفق الإجراءات المعتمدة.", "وتفضلوا بقبول فائق الاحترام والتقدير."),
    ("policy", "لائحة وتعليمات", "تعليمات تنظيم إجراءات العمل", "تحدد هذه التعليمات المبادئ العامة لتنظيم العمل ومراجعة المستندات.", "يلتزم المختصون بالرجوع إلى النص المعتمد وتوثيق مصدر كل تعديل.", "لا يجوز استبدال النصوص الرسمية أو تعديل مدلولها أثناء التنسيق."),
    ("research", "بحث ودراسة", "دراسة تحليلية لأساليب تنظيم المستندات", "تتناول الدراسة أثر توحيد الأنماط الطباعية في سهولة قراءة المستندات.", "تعتمد المقارنة على وضوح العناوين واتساق الفقرات والجداول وتسلسل المعلومات.", "تدعم النتائج اعتماد دليل موحد للتنسيق مع مراعاة طبيعة كل مستند."),
    ("procedure", "إجراء تشغيلي", "إجراء مراجعة المستندات", "يوضح هذا الإجراء تسلسل العمل عند استلام مستند يحتاج إلى المراجعة.", "يجب تسجيل الملاحظات وربط كل إجراء بمسؤول ومرجع واضح.", "يتم حفظ النسخة النهائية بعد المراجعة والاعتماد."),
    ("announcement", "إعلان إداري", "إعلان بشأن تنظيم استقبال الطلبات", "تعلن الإدارة عن تنظيم استقبال الطلبات خلال الفترة المحددة وفق المواعيد المعلنة.", "على مقدمي الطلبات التأكد من اكتمال المستندات والبيانات المطلوبة.", "تعلن أي تحديثات من خلال القنوات الرسمية."),
    ("schedule", "جدول زمني", "جدول متابعة الأعمال", "يبين الجدول مراحل التنفيذ ومواعيد المتابعة والمسؤوليات.", "تحدث حالة كل مرحلة عند ورود مستجدات موثقة.", "تستخدم المواعيد الواردة لأغراض التدريب فقط."),
    ("form", "نموذج إداري", "نموذج طلب مراجعة بيانات", "الغرض من النموذج تسجيل طلب المراجعة والحقول اللازمة لمتابعته.", "رقم الطلب: DEMO-001 | تاريخ افتراضي: 2026/01/01 | الحالة: تجريبي", "تراجع البيانات بمعرفة الموظف المختص قبل الحفظ."),
]

def rtl(p):
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    ppr = p._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    ppr.append(bidi)

def set_run(run, size, bold, color):
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for key in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn("w:" + key), "Arial")

def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)

def add_para(doc, text, style, size, bold, color, align=None):
    p = doc.add_paragraph(style=style)
    rtl(p)
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_together = True
    set_run(p.add_run(text), size, bold, color)
    return p

def make_docx(path, family, title, intro, detail, conclusion, palette, variant):
    accent, pale, secondary = palette
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.0 if variant == 0 else 2.4)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.1)
    section.right_margin = Cm(2.1)
    section.header_distance = Cm(0.8)
    section.footer_distance = Cm(0.8)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11 if variant == 0 else 12)

    header = section.header.paragraphs[0]
    rtl(header)
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(header.add_run("مكتبة تدريب Word AI — نموذج افتراضي"), 9, True, secondary)

    add_para(doc, family, "Subtitle", 11, True, secondary, WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc, title, "Title", 20 if variant == 0 else 18, True, accent, WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc, "مقدمة", "Heading 1", 15, True, accent)
    add_para(doc, intro, "Normal", 11 if variant == 0 else 12, False, "263238")
    add_para(doc, "نطاق العمل", "Heading 1", 15, True, accent)
    add_para(doc, detail, "Normal", 11 if variant == 0 else 12, False, "263238")
    add_para(doc, "عناصر المتابعة", "Heading 2", 13, True, secondary)
    for text in ("مراجعة البيانات ومطابقتها مع المصدر.", "تسجيل الملاحظات والإجراءات بصورة واضحة.", "حفظ النسخة المعتمدة وإتاحة الرجوع إليها."):
        add_para(doc, text, "List Bullet", 11, False, "263238")
    add_para(doc, "خطوات التنفيذ", "Heading 2", 13, True, secondary)
    for text in ("استلام المستند والتحقق من اكتماله.", "تصنيف محتوياته وتحديد مواضع المراجعة.", "اعتماد النسخة النهائية وحفظها."):
        add_para(doc, text, "List Number", 11, False, "263238")
    add_para(doc, "ملاحظة توضيحية", "Heading 2", 13, True, secondary)
    add_para(doc, "جميع الأسماء والأرقام والقيم الواردة في هذا المثال افتراضية ومخصصة للتدريب.", "Quote", 10, False, "59636E")
    add_para(doc, "توضيح شكل توضيحي: نموذج ترتيب البيانات", "Caption", 9, False, secondary)

    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    headers = ("البند", "الوصف", "الحالة")
    for i, value in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = value
        shade(cell, accent)
    rows = [
        ("مراجعة البيانات", "مطابقة الحقول", "مكتمل"),
        ("مراجعة المستند", "التحقق من المرفقات", "قيد المراجعة"),
        ("حفظ النسخة", "تسجيل النسخة النهائية", "تجريبي"),
    ]
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = value
    for ri, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if ri and ri % 2 == 0:
                shade(cell, pale)
            for p in cell.paragraphs:
                rtl(p)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    set_run(run, 9, ri == 0, "FFFFFF" if ri == 0 else "263238")

    add_para(doc, "الخلاصة", "Heading 1", 15, True, accent)
    add_para(doc, conclusion, "Normal", 11 if variant == 0 else 12, False, "263238")
    footer = section.footer.paragraphs[0]
    rtl(footer)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(footer.add_run("وثيقة تدريبية — لا تستخدم كوثيقة رسمية"), 8, False, "687783")
    doc.save(path)

def main():
    WORD.mkdir(parents=True, exist_ok=True)
    manifest = []
    for index, item in enumerate(FAMILIES):
        key, family, title, intro, detail, conclusion = item
        for variant in range(2):
            palette = PALETTES[(index + variant * 2) % len(PALETTES)]
            name = f"{index + 1:02d}_{key}_theme_{variant + 1}.docx"
            path = WORD / name
            make_docx(path, family, title, intro, detail, conclusion, palette, variant)
            manifest.append({
                "file": f"word/{name}", "family": family,
                "theme": palette[0], "synthetic": True
            })
    (OUT / "word_manifest.json").write_text(
        json.dumps({"version": 2, "count": len(manifest), "documents": manifest},
                   ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"تم إنشاء {len(manifest)} ملف Word منسق في {WORD}")
    print("الفئات: تقارير، شؤون طلاب، محاضر، كشوف، مالية، خطابات، لوائح، أبحاث، إجراءات، إعلانات، جداول، نماذج.")
    print("جميع البيانات افتراضية.")

if __name__ == "__main__":
    main()
