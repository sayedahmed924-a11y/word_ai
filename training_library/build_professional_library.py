"""Generate a synthetic Arabic Word+HTML style-training library (no real student data)."""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "generated"
WORD_DIR = OUT / "word"
HTML_DIR = OUT / "html"
ALL_DIR = OUT / "all"

# Two distinct synthetic examples per category; the labels are inferred from their Arabic text.
PALETTES = {
    "report": ("245B78", "E7F0F5", "D2E2EB"),
    "student": ("245A8D", "E8F1FA", "D5E5F4"),
    "minutes": ("586579", "EEF0F3", "DCE1E8"),
    "data": ("28766B", "E7F3F0", "D3E9E3"),
    "finance": ("8A6424", "F7F1E5", "EDE1C7"),
    "letter": ("344F75", "EDF1F7", "DCE4F0"),
}

SAMPLES = [
    {
        "key": "report", "label": "تقرير إداري",
        "docs": [
            ("تقرير متابعة الإجراءات الإدارية", "تقرير", [
                ("مقدمة", "يقدم هذا التقرير ملخصًا لمتابعة الإجراءات الإدارية خلال الفترة المحددة، ويوضح النتائج وما تم إنجازه."),
                ("الإجراءات", "تمت مراجعة الطلبات الواردة، وتحديث سجل المتابعة، والتحقق من اكتمال المستندات وفق الإجراءات المعتمدة."),
                ("النتائج", "أظهرت نتائج المراجعة انتظام تسجيل المعاملات، مع وجود بعض الطلبات التي تحتاج إلى استكمال البيانات."),
                ("التوصيات", "يوصي التقرير بتوحيد نماذج المتابعة، وتحديد مسؤول لكل إجراء، ومراجعة مؤشرات الأداء بصورة دورية."),
            ]),
            ("تقرير نتائج أعمال الوحدة", "تقرير", [
                ("نطاق التقرير", "يتناول التقرير نتائج أعمال الوحدة الإدارية ومعدلات إنجاز المعاملات خلال دورة العمل."),
                ("ملخص النتائج", "تم استكمال مراجعة الملفات، وتصنيف المعاملات، وإعداد بيان بالموضوعات التي تتطلب متابعة."),
                ("الملاحظات", "تحتاج بعض الإجراءات إلى توضيح مسار الاعتماد وتحديث سجل الملاحظات."),
                ("الخاتمة", "يعرض هذا التقرير ما تم رصده لأغراض المتابعة واتخاذ الإجراءات المناسبة."),
            ]),
        ],
    },
    {
        "key": "student", "label": "مستند شؤون طلاب",
        "docs": [
            ("بيان حالة طالب", "شؤون الطلاب", [
                ("بيانات الطالب", "اسم الطالب: نموذج تجريبي | الرقم الجامعي: 000000 | الفرقة: الأولى | القسم: عام"),
                ("بيانات القيد", "يوضح هذا المستند حالة القيد والفرقة الدراسية والبيانات المسجلة لدى شؤون الطلاب."),
                ("النتيجة", "النتيجة الدراسية: مستوفٍ للمراجعة | العام الجامعي: 2026–2027"),
                ("ملاحظات شؤون الطلاب", "هذا نموذج تدريبي ببيانات افتراضية، ولا يمثل سجل طالب حقيقي."),
            ]),
            ("طلب مراجعة ملف طالب", "شؤون الطلاب", [
                ("موضوع الطلب", "طلب مراجعة ملف طالب والتحقق من اكتمال مستندات القيد."),
                ("بيانات الطالب", "اسم الطالب: طالب افتراضي | الرقم الجامعي: 111111 | الفرقة: الإعدادية"),
                ("الإجراءات", "تراجع إدارة شؤون الطلاب مستندات الطالب وبيانات القيد والنتيجة، ثم تسجل نتيجة المراجعة."),
                ("القرار", "يعرض الطلب على الموظف المختص لاستكمال الإجراء وفق القواعد المعتمدة."),
            ]),
        ],
    },
    {
        "key": "minutes", "label": "محضر اجتماع",
        "docs": [
            ("محضر اجتماع لجنة المتابعة", "محضر اجتماع", [
                ("بيانات الاجتماع", "محضر اجتماع اللجنة المنعقد لمتابعة الأعمال الإدارية."),
                ("الحضور", "رئيس الاجتماع، مقرر اللجنة، أعضاء اللجنة، وممثل الإدارة المختصة."),
                ("جدول الأعمال", "مراجعة الموضوعات المدرجة، ومتابعة القرارات السابقة، ومناقشة خطة العمل."),
                ("التوصيات", "أوصت اللجنة بتحديث سجل المتابعة وإحالة الموضوعات المكتملة إلى جهة الاعتماد."),
                ("القرارات", "تم الاتفاق على متابعة التنفيذ وعرض الموقف في الاجتماع القادم."),
            ]),
            ("محضر اجتماع مراجعة النماذج", "محضر اجتماع", [
                ("افتتاح الاجتماع", "بدأ الاجتماع لمناقشة تطوير النماذج الإدارية وتوحيد أسلوب حفظها."),
                ("الحضور", "أعضاء فريق العمل وممثلو الإدارات ذات الصلة."),
                ("المناقشات", "ناقش الحضور حقول النماذج وآلية المراجعة والتوقيع وحفظ النسخ."),
                ("القرارات", "اعتماد مسودة موحدة للعرض على المسؤول المختص قبل الاستخدام."),
            ]),
        ],
    },
    {
        "key": "data", "label": "كشف بيانات",
        "docs": [
            ("كشف بيانات الطلاب", "كشف", [
                ("بيان الطلاب", "يتضمن الكشف الاسم والرقم الجامعي والفرقة والقسم والحالة."),
                ("ملاحظات الكشف", "البيانات الواردة افتراضية لأغراض التدريب واختبار تنسيق الجداول."),
            ], [["م", "الاسم", "الرقم الجامعي", "الفرقة", "الحالة"], ["1", "طالب افتراضي أ", "000001", "الأولى", "قيد المراجعة"], ["2", "طالب افتراضي ب", "000002", "الثانية", "مستمر"], ["3", "طالب افتراضي ج", "000003", "الثالثة", "مستمر"]]),
            ("كشف متابعة النتائج", "كشف", [
                ("بيان النتائج", "يوضح الكشف الدرجة والمجموع والتقدير والنتيجة لكل سجل افتراضي."),
                ("تنبيه", "هذا الجدول تجريبي ولا يتضمن بيانات حقيقية."),
            ], [["م", "الاسم", "الرقم", "المجموع", "التقدير"], ["1", "اسم تجريبي 1", "100001", "450", "جيد جدًا"], ["2", "اسم تجريبي 2", "100002", "420", "جيد"], ["3", "اسم تجريبي 3", "100003", "390", "مقبول"]]),
        ],
    },
    {
        "key": "finance", "label": "مستند مالي",
        "docs": [
            ("بيان الرسوم الدراسية", "رسوم", [
                ("بيانات الرسوم", "يوضح هذا البيان الرسوم الدراسية والمبلغ المستحق والخصم والمدفوع والمتبقي."),
                ("الإجمالي", "إجمالي الرسوم: 2000 جنيه | الخصم: 200 جنيه | المدفوع: 1000 جنيه | المتبقي: 800 جنيه."),
                ("ملاحظات مالية", "القيم الواردة افتراضية للتدريب ولا تستخدم في أي مطالبة مالية فعلية."),
            ], [["البند", "المبلغ"], ["الرسوم الدراسية", "2000 جنيه"], ["الخصم", "200 جنيه"], ["المدفوع", "1000 جنيه"], ["المتبقي", "800 جنيه"]]),
            ("إيصال توريد تجريبي", "إيصال", [
                ("بيانات السداد", "تم إعداد هذا النموذج لتوضيح تنسيق إيصال مالي تجريبي."),
                ("المبلغ", "مبلغ التوريد: 750 جنيه فقط لا غير."),
                ("تفاصيل العملية", "رقم العملية: DEMO-002 | طريقة السداد: نقدي | حالة السداد: تجريبي."),
            ], [["البيان", "القيمة"], ["رقم العملية", "DEMO-002"], ["المبلغ", "750 جنيه"], ["حالة السداد", "تجريبي"]]),
        ],
    },
    {
        "key": "letter", "label": "خطاب رسمي",
        "docs": [
            ("خطاب رسمي بشأن استكمال البيانات", "خطاب", [
                ("الموضوع: استكمال البيانات", "السيد الأستاذ / المسؤول المختص\nتحية طيبة وبعد،\nنحيط سيادتكم علمًا بأنه يرجى مراجعة البيانات واستكمال الحقول المطلوبة قبل اعتماد المعاملة."),
                ("الإجراء المطلوب", "يرجى التكرم باتخاذ اللازم، وموافاة الإدارة بما يفيد إتمام المراجعة."),
                ("الخاتمة", "وتفضلوا بقبول فائق الاحترام والتقدير."),
            ]),
            ("خطاب إحالة مستندات", "خطاب", [
                ("الموضوع: إحالة مستندات للمراجعة", "السيد الأستاذ / مدير الإدارة\nتحية طيبة وبعد،\nنرفق لسيادتكم المستندات المشار إليها لمراجعتها وإبداء الرأي بشأنها."),
                ("المطلوب", "يرجى التفضل بمراجعة المرفقات وإعادة الملف بعد استكمال الملاحظات إن وجدت."),
                ("الخاتمة", "وتفضلوا بقبول وافر الاحترام."),
            ]),
        ],
    },
]

def set_rtl(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    ppr.append(bidi)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

def set_cell_shading(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)

def set_run(run, size=11, bold=False, color="263238"):
    run.font.name = "Arial"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for key in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn("w:" + key), "Arial")
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)

def build_docx(path, title, sections, palette, table_rows=None, variant=0):
    accent, pale, table_fill = palette
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(2.0 if variant == 0 else 2.3)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(11 if variant == 0 else 12)
    p = doc.add_paragraph()
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("نموذج تدريبي تجريبي — مكتبة Word AI")
    set_run(r, 9, True, accent)
    p = doc.add_paragraph()
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    set_run(r, 19 if variant == 0 else 17, True, accent)
    for heading, body in sections:
        p = doc.add_paragraph()
        set_rtl(p)
        r = p.add_run(heading)
        set_run(r, 14, True, accent)
        for line in body.split("\n"):
            p = doc.add_paragraph()
            set_rtl(p)
            p.paragraph_format.space_after = Pt(7 if variant == 0 else 5)
            p.paragraph_format.line_spacing = 1.15 if variant == 0 else 1.2
            r = p.add_run(line)
            set_run(r, 11 if variant == 0 else 12, False)
    if table_rows:
        table = doc.add_table(rows=0, cols=len(table_rows[0]))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        for ri, row in enumerate(table_rows):
            cells = table.add_row().cells
            for ci, value in enumerate(row):
                cells[ci].text = str(value)
                cells[ci].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                set_cell_shading(cells[ci], accent if ri == 0 else (pale if ri % 2 else "FFFFFF"))
                for para in cells[ci].paragraphs:
                    set_rtl(para)
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in para.runs:
                        set_run(run, 10, ri == 0, "FFFFFF" if ri == 0 else "263238")
    footer = sec.footer.paragraphs[0]
    set_rtl(footer)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = footer.add_run("نسخة تدريبية ببيانات افتراضية")
    set_run(rr, 8, False, "667788")
    doc.save(path)

def build_html(path, title, sections, palette, table_rows=None, variant=0):
    accent, pale, table_fill = palette
    rows = ""
    if table_rows:
        for ri, row in enumerate(table_rows):
            tag = "th" if ri == 0 else "td"
            rows += "<tr>" + "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in row) + "</tr>"
    body = []
    for heading, text in sections:
        body.append(f"<section><h2>{html.escape(heading)}</h2><p>{html.escape(text).replace(chr(10), '<br>')}</p></section>")
    if table_rows:
        body.append(f"<table><tbody>{rows}</tbody></table>")
    css = f"""
    @page{{size:A4;margin:2cm}}
    *{{box-sizing:border-box}} body{{direction:rtl;text-align:right;font-family:Tahoma,Arial,sans-serif;color:#263238;background:#fff;font-size:{14 if variant else 13}px;line-height:1.85;margin:32px}}
    .top{{text-align:center;color:#{accent};font-size:12px;border-bottom:3px solid #{accent};padding-bottom:12px}}
    h1{{text-align:center;color:#{accent};font-size:{25 if variant else 27}px;margin:25px 0}}
    h2{{color:#{accent};font-size:18px;background:#{pale};border-right:5px solid #{accent};padding:8px 12px;margin-top:22px}}
    p{{margin:8px 0 16px;text-align:justify}}
    table{{width:100%;border-collapse:collapse;margin-top:20px}} th{{background:#{accent};color:white}} td,th{{border:1px solid #{table_fill};padding:9px;text-align:center}} tr:nth-child(even) td{{background:#{pale}}}
    .foot{{text-align:center;color:#667788;border-top:1px solid #{table_fill};margin-top:35px;padding-top:10px;font-size:11px}}
    """
    document = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style></head><body>
    <div class="top">نموذج تدريبي تجريبي — مكتبة Word AI</div><h1>{html.escape(title)}</h1>{''.join(body)}
    <div class="foot">نسخة تدريبية ببيانات افتراضية</div></body></html>"""
    path.write_text(document, encoding="utf-8")

def main():
    WORD_DIR.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    ALL_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for category in SAMPLES:
        palette = PALETTES[category["key"]]
        for index, item in enumerate(category["docs"], start=1):
            title, _, sections, *rest = item
            table_rows = rest[0] if rest else None
            stem = f'{category["key"]}_{index:02d}'
            word_path = WORD_DIR / f"{stem}.docx"
            html_path = HTML_DIR / f"{stem}.html"
            build_docx(word_path, title, sections, palette, table_rows, index % 2)
            build_html(html_path, title, sections, palette, table_rows, index % 2)
            shutil.copy2(word_path, ALL_DIR / word_path.name)
            shutil.copy2(html_path, ALL_DIR / html_path.name)
            manifest.append({
                "category": category["label"], "docx": str(word_path.relative_to(ROOT)),
                "html": str(html_path.relative_to(ROOT)), "synthetic": True
            })
    (OUT / "manifest.json").write_text(
        json.dumps({"version": 1, "count": len(manifest), "samples": manifest},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"تم إنشاء {len(manifest)} ملف Word و{len(manifest)} ملف HTML.")
    print(f"ملفات Word: {WORD_DIR}")
    print(f"ملفات HTML: {HTML_DIR}")
    print(f"كل ملفات التدريب معًا للاختيار مرة واحدة: {ALL_DIR}")
    print("البيانات افتراضية بالكامل. افتح صفحة Word AI واختر الملفات من المجلدين للتدريب.")

if __name__ == "__main__":
    main()
