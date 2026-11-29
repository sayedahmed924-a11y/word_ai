from docx import Document

from tiny_color_ai import (
    contrast_ratio, extract_html_style_profile, learn_from_html,
    list_style_profiles, record_style_feedback, select_style_profile,
)
from smart_engine import format_smart_document


def _html(path):
    path.write_text("""<!doctype html><html lang="ar" dir="rtl"><head>
    <style>
      h1 { color: #123456; font-size: 24px; text-align: center; }
      h2, h3 { color: #2468AC; font-size: 18px; }
      p { color: #263238; font-size: 16px; margin-bottom: 8px; }
      th { color: #FFFFFF; background-color: #123456; border-color: #789ABC; }
      td { border-color: #789ABC; }
    </style></head><body>
    <h1>عنوان</h1><h2>عنوان فرعي</h2><p>فقرة عربية</p>
    <table><tr><th>اسم</th></tr><tr><td>قيمة</td></tr></table>
    </body></html>""", encoding="utf-8")


def test_extract_html_colors_and_sizes(tmp_path):
    sample = tmp_path / "sample.html"
    _html(sample)
    profile = extract_html_style_profile(sample)
    assert profile["title_color"] == (18, 52, 86)
    assert profile["heading_color"] == (36, 104, 172)
    assert profile["table_fill"] == "123456"
    assert contrast_ratio(profile["table_header_text"], (18, 52, 86)) >= 4.5
    assert profile["font_size"] == 12.0
    assert profile["title_size"] == 18.0


def test_local_css_and_inline_styles(tmp_path):
    css = tmp_path / "theme.css"
    css.write_text(".special { color: #AA2200; font-size: 20px; }", encoding="utf-8")
    html = tmp_path / "external.html"
    html.write_text(
        '<link rel="stylesheet" href="theme.css">'
        '<h2 class="special" style="text-align:center">عنوان</h2>',
        encoding="utf-8",
    )
    profile = extract_html_style_profile(html)
    assert profile["heading_color"] == (170, 34, 0)
    assert profile["heading_size"] == 15.0
    assert profile["heading_align"] == "center"


def test_contrast_helpers():
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) > 20
    assert contrast_ratio((255, 255, 255), (18, 52, 86)) >= 4.5


def test_learning_selection_and_feedback(tmp_path):
    sample = tmp_path / "sample.html"
    _html(sample)
    db = tmp_path / "tiny.sqlite3"
    learned = learn_from_html([sample], "قالب شؤون الطلاب", "مستند شؤون طلاب", db)
    assert learned["sample_count"] == 1
    selected = select_style_profile("مستند شؤون طلاب", db)
    assert selected["label"] == "قالب شؤون الطلاب"
    profile_id = selected["tiny_color_profile_id"]
    record_style_feedback(profile_id, "مستند شؤون طلاب", True, db)
    rows = list_style_profiles(db)
    assert rows[0]["accepted"] == 1


def test_docx_format_preserves_text_with_tiny_profile(tmp_path):
    sample = tmp_path / "sample.html"
    _html(sample)
    db = tmp_path / "tiny.sqlite3"
    learn_from_html([sample], "قالب شؤون الطلاب", "مستند شؤون طلاب", db)

    source = tmp_path / "source.docx"
    output = tmp_path / "formatted.docx"
    doc = Document()
    doc.add_paragraph("بيانات الطلاب")
    doc.add_paragraph("اسم الطالب: أحمد")
    doc.add_paragraph("الرقم الجامعي: 12345")
    doc.add_paragraph("القسم: مدني")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "الاسم"
    table.cell(0, 1).text = "الرقم"
    table.cell(1, 0).text = "أحمد"
    table.cell(1, 1).text = "12345"
    doc.save(source)

    result = format_smart_document(source, output, style_profile="tiny-ai",
                                   tiny_color_db_path=db)
    assert result["content_verified"] is True
    assert result["tiny_color_profile_id"] is not None
    assert result["style_profile"] == "قالب شؤون الطلاب"
    formatted = Document(output)
    assert formatted.paragraphs[0].text == "بيانات الطلاب"
    assert formatted.tables[0].cell(1, 1).text == "12345"
    header_color = formatted.tables[0].cell(0, 0).paragraphs[0].runs[0].font.color.rgb
    assert str(header_color) == "FFFFFF"
