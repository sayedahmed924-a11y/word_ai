
import sys, re, shutil
from pathlib import Path
from datetime import datetime

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

try:
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QPushButton, QFileDialog, QLineEdit, QTextEdit, QProgressBar,
        QMessageBox, QGroupBox, QCheckBox
    )
    from PySide6.QtCore import Qt
except ImportError:
    print("PySide6 is not installed. Run: pip install -r requirements.txt")
    raise

APP_NAME = "Word AI Formatter - Offline"

def set_cell_shading(cell, fill="DCE6F1"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcPr.append(shd)
    shd.set(qn("w:fill"), fill)

def set_cell_border(cell, color="B7C9D6", size="6"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = tcPr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:color"), color)

def set_paragraph_rtl(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    bidi = pPr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        pPr.append(bidi)
    bidi.set(qn("w:val"), "1")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

def set_run_font(run, name="Arial", size=12, bold=None, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run._element.rPr.rFonts.set(qn("w:cs"), name)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)

def is_heading(text):
    s = text.strip()
    if not s or len(s) > 110:
        return False
    if re.match(r"^(الباب|الفصل|القسم|أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً)\b", s):
        return True
    if re.match(r"^[0-9٠-٩]+[\.\-ـــ\)]\s*\S", s) and len(s) < 85:
        return True
    if s.endswith(":") and len(s) < 75:
        return True
    letters = re.sub(r"[\W\d_]", "", s)
    if len(s) < 65 and letters and (s.isupper() or (len(s.split()) <= 6 and not s.endswith((".", "،", "؛")))):
        return True
    return False

def is_list_item(text):
    return bool(re.match(r"^\s*([•●▪\-–]|\d+[\.\)]|[٠-٩]+[\.\)])\s+", text))

def format_document(source, destination, rtl=True, tables=True):
    doc = Document(source)
    stats = {"paragraphs": len(doc.paragraphs), "headings": 0, "tables": len(doc.tables), "list_items": 0}
    section = doc.sections[0] if doc.sections else None
    if section:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(2.0)

    # Base styles
    for style_name in ("Normal", "Body Text"):
        try:
            st = doc.styles[style_name]
            st.font.name = "Arial"
            st._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
            st.font.size = Pt(12)
        except Exception:
            pass

    for p in doc.paragraphs:
        text = p.text.strip()
        if rtl:
            set_paragraph_rtl(p)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        if not text:
            continue
        if is_heading(text):
            stats["headings"] += 1
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(7)
            p.paragraph_format.keep_with_next = True
            for run in p.runs:
                set_run_font(run, size=15, bold=True, color=(31, 78, 121))
        elif is_list_item(text):
            stats["list_items"] += 1
            p.paragraph_format.right_indent = Cm(0.35)
            for run in p.runs:
                set_run_font(run, size=11)
        else:
            for run in p.runs:
                set_run_font(run, size=12)
        # preserve existing emphasis where possible; only set font properties

    if tables:
        for table in doc.tables:
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.style = "Table Grid"
            for ri, row in enumerate(table.rows):
                for cell in row.cells:
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    set_cell_border(cell)
                    if ri == 0:
                        set_cell_shading(cell, "D9EAF7")
                    for p in cell.paragraphs:
                        if rtl:
                            set_paragraph_rtl(p)
                        p.paragraph_format.space_after = Pt(3)
                        for run in p.runs:
                            set_run_font(run, size=10.5, bold=(ri == 0),
                                         color=(31, 78, 121) if ri == 0 else None)

    # Header / footer, without deleting existing text
    for sec in doc.sections:
        if sec.header and not any(p.text.strip() for p in sec.header.paragraphs):
            hp = sec.header.paragraphs[0]
            hp.text = "مستند منسق بواسطة Word AI Formatter"
            if rtl: set_paragraph_rtl(hp)
            for r in hp.runs: set_run_font(r, size=9, color=(100, 100, 100))
        if sec.footer:
            fp = sec.footer.paragraphs[0]
            if not fp.text.strip():
                fp.text = "نسخة منسقة — يُرجى مراجعة البيانات قبل الاعتماد"
                if rtl: set_paragraph_rtl(fp)
                for r in fp.runs: set_run_font(r, size=8, color=(120, 120, 120))

    doc.core_properties.title = doc.core_properties.title or "مستند منسق"
    doc.core_properties.comments = "تم تنسيق المستند آليًا مع الحفاظ على النصوص الأصلية قدر الإمكان."
    doc.save(destination)
    return stats

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(850, 650)
        self.source = ""
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        title = QLabel("Word AI Formatter")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:24px;font-weight:700;color:#24527a;padding:10px")
        subtitle = QLabel("منسق مستندات Word باللغة العربية — يعمل محليًا دون إنترنت")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color:#586575;font-size:13px")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        group = QGroupBox("1) اختيار المستند")
        gl = QVBoxLayout(group)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setReadOnly(True)
        self.path.setPlaceholderText("اختر ملف Word بصيغة DOCX")
        browse = QPushButton("اختيار ملف")
        browse.clicked.connect(self.choose_file)
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        gl.addLayout(row)
        layout.addWidget(group)

        opts = QGroupBox("2) خيارات التنسيق")
        ol = QHBoxLayout(opts)
        self.rtl = QCheckBox("ضبط اتجاه العربية من اليمين لليسار")
        self.rtl.setChecked(True)
        self.tables = QCheckBox("تنسيق الجداول")
        self.tables.setChecked(True)
        ol.addWidget(self.rtl)
        ol.addWidget(self.tables)
        layout.addWidget(opts)

        self.status = QLabel("جاهز — اختر ملف DOCX للبدء.")
        self.status.setStyleSheet("padding:8px;background:#eef3f7;border-radius:5px")
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        buttons = QHBoxLayout()
        self.run_btn = QPushButton("تحليل وتنسيق المستند")
        self.run_btn.setEnabled(False)
        self.run_btn.clicked.connect(self.run_format)
        self.open_btn = QPushButton("فتح مجلد الناتج")
        self.open_btn.clicked.connect(self.open_output_folder)
        buttons.addWidget(self.run_btn)
        buttons.addWidget(self.open_btn)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("تقرير التحليل"))
        self.report = QTextEdit()
        self.report.setReadOnly(True)
        self.report.setPlaceholderText("سيظهر هنا ملخص المستند بعد التنسيق.")
        layout.addWidget(self.report, 1)

        note = QLabel("تنبيه: النسخة الأولى تنسق النصوص والجداول الموجودة وتحافظ على محتواها. راجع الملف الناتج قبل استخدامه رسميًا.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#805b20;padding:8px")
        layout.addWidget(note)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "اختيار مستند Word", "", "Word Documents (*.docx)")
        if path:
            self.source = path
            self.path.setText(path)
            self.run_btn.setEnabled(True)
            self.status.setText("تم اختيار الملف. اضغط تحليل وتنسيق.")

    def run_format(self):
        if not self.source:
            return
        try:
            self.progress.setValue(20)
            src = Path(self.source)
            out_dir = src.parent / "WordAI_Output"
            out_dir.mkdir(exist_ok=True)
            destination = out_dir / f"{src.stem}_formatted.docx"
            self.status.setText("جارٍ تحليل المستند وتنسيقه...")
            QApplication.processEvents()
            stats = format_document(self.source, destination, self.rtl.isChecked(), self.tables.isChecked())
            self.progress.setValue(100)
            self.status.setText(f"اكتمل التنسيق: {destination}")
            self.report.setPlainText(
                f"نتيجة المعالجة\n"
                f"-------------------------\n"
                f"الفقرات: {stats['paragraphs']}\n"
                f"العناوين التي تم التعرف عليها: {stats['headings']}\n"
                f"الجداول: {stats['tables']}\n"
                f"العناصر الشبيهة بالقوائم: {stats['list_items']}\n\n"
                f"ملف الناتج:\n{destination}\n\n"
                "ملاحظة: لم يتم حذف الفقرات أو إعادة كتابة الأسماء والأرقام. "
                "التعرف على العناوين في هذه النسخة يعتمد على قواعد محلية خفيفة."
            )
            QMessageBox.information(self, "اكتمل", f"تم إنشاء الملف:\n{destination}")
        except Exception as e:
            self.progress.setValue(0)
            QMessageBox.critical(self, "خطأ", f"تعذر تنسيق الملف:\n{e}")
            self.status.setText("حدث خطأ أثناء المعالجة.")

    def open_output_folder(self):
        if self.source:
            folder = str(Path(self.source).parent / "WordAI_Output")
            Path(folder).mkdir(exist_ok=True)
            if sys.platform.startswith("win"):
                import os
                os.startfile(folder)
            else:
                QMessageBox.information(self, "مجلد الناتج", folder)

def main():
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyleSheet("""
        QWidget { font-family: Arial; font-size: 12px; }
        QPushButton { padding: 9px 16px; background:#24527a; color:white; border:0; border-radius:5px; }
        QPushButton:disabled { background:#9aa8b4; }
        QLineEdit, QTextEdit { padding:7px; border:1px solid #c8d2dc; border-radius:4px; }
        QGroupBox { font-weight: bold; margin-top:10px; }
    """)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
