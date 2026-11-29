
import sys, re, shutil, webbrowser, tempfile, csv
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
        QMessageBox, QGroupBox, QCheckBox, QComboBox, QProgressDialog
    )
    from PySide6.QtCore import Qt
except ImportError:
    print("PySide6 is not installed. Run: pip install -r requirements.txt")
    raise

APP_NAME = "Word AI Formatter - Offline 2.0"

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

def format_document(source, destination, rtl=True, tables=True, convert_to_tables=False, style_profile="auto"):
    from smart_engine import format_smart_document
    return format_smart_document(source, destination, rtl=rtl, format_tables=tables, convert_to_tables=convert_to_tables, style_profile=style_profile)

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
        self.convert_tables = QCheckBox("تحويل مجموعات (عنوان: قيمة) الواضحة إلى جداول")
        self.convert_tables.setChecked(False)
        ol.addWidget(self.rtl)
        ol.addWidget(self.tables)
        ol.addWidget(self.convert_tables)
        self.profile = QComboBox()
        self.profile.addItem("اختيار تلقائي حسب نوع المستند", "auto")
        self.profile.addItem("مستند رسمي", "official")
        self.profile.addItem("تقرير إداري", "report")
        self.profile.addItem("محضر اجتماع", "minutes")
        self.profile.addItem("كشف بيانات / مستند مالي", "data")
        ol.addWidget(QLabel("قالب التنسيق:"))
        ol.addWidget(self.profile)
        layout.addWidget(opts)

        self.status = QLabel("جاهز — اختر ملف DOCX للبدء.")
        self.status.setStyleSheet("padding:8px;background:#eef3f7;border-radius:5px")
        self.refresh_learned_profiles()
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
        self.preview_before_btn = QPushButton("معاينة الأصل")
        self.preview_before_btn.setEnabled(False)
        self.preview_before_btn.clicked.connect(self.preview_original)
        self.preview_after_btn = QPushButton("معاينة الناتج")
        self.preview_after_btn.setEnabled(False)
        self.preview_after_btn.clicked.connect(self.preview_formatted)
        self.open_html_btn = QPushButton("فتح نسخة HTML المنسقة")
        self.open_html_btn.setEnabled(False)
        self.open_html_btn.clicked.connect(self.open_html_output)
        self.import_html_btn = QPushButton("استيراد HTML إلى Word")
        self.import_html_btn.clicked.connect(self.import_html_document)
        self.analyze_btn = QPushButton("تحليل البيانات واقتراح جدول")
        self.analyze_btn.setEnabled(False)
        self.analyze_btn.clicked.connect(self.analyze_structure)
        self.suggestion_btn = QPushButton("إنشاء نسخة مقترحة")
        self.suggestion_btn.setEnabled(False)
        self.suggestion_btn.clicked.connect(self.create_suggestion)
        self.export_csv_btn = QPushButton("تصدير النتائج إلى CSV")
        self.export_csv_btn.setEnabled(False)
        self.export_csv_btn.clicked.connect(self.export_analysis_csv)
        self.rebuild_btn = QPushButton("مراجعة وإعادة بناء المستند")
        self.rebuild_btn.setEnabled(False)
        self.rebuild_btn.clicked.connect(self.review_and_rebuild)
        self.train_btn = QPushButton("تدريب من ملفات Word / HTML")
        self.train_btn.clicked.connect(self.train_from_examples)
        self.train_folder_btn = QPushButton("تدريب من مجلد HTML كامل")
        self.train_folder_btn.clicked.connect(self.train_from_html_folder)
        self.ai_dashboard_btn = QPushButton("لوحة الذكاء الاصطناعي")
        self.ai_dashboard_btn.clicked.connect(self.show_ai_dashboard)
        buttons.addWidget(self.train_btn)
        buttons.addWidget(self.train_folder_btn)
        buttons.addWidget(self.ai_dashboard_btn)
        buttons.addWidget(self.run_btn)
        buttons.addWidget(self.open_btn)
        buttons.addWidget(self.preview_before_btn)
        buttons.addWidget(self.preview_after_btn)
        buttons.addWidget(self.open_html_btn)
        buttons.addWidget(self.import_html_btn)
        buttons.addWidget(self.analyze_btn)
        buttons.addWidget(self.suggestion_btn)
        buttons.addWidget(self.export_csv_btn)
        buttons.addWidget(self.rebuild_btn)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("تقرير التحليل"))
        self.report = QTextEdit()
        self.report.setReadOnly(True)
        self.report.setPlaceholderText("سيظهر هنا ملخص المستند بعد التنسيق.")
        layout.addWidget(self.report, 1)
        self.last_output = None
        self.last_html_output = None
        self.last_analysis = None

        note = QLabel("تنبيه: تحويل الفقرات إلى جداول اختياري ويعمل فقط مع مجموعات واضحة بصيغة (عنوان: قيمة). راجع الملف الناتج قبل استخدامه رسميًا.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#805b20;padding:8px")
        layout.addWidget(note)


    def refresh_learned_profiles(self):
        try:
            from style_learning import load_style_library
            current = self.profile.currentData() if hasattr(self, "profile") else None
            library = load_style_library()
            for index in range(self.profile.count() - 1, -1, -1):
                if str(self.profile.itemData(index)).startswith("learned:"):
                    self.profile.removeItem(index)
            for name, profile in sorted(library.items()):
                self.profile.addItem(
                    f"أسلوب متعلم: {profile.get('label', name)} ({profile.get('sample_count', 0)} نموذج)",
                    "learned:" + name
                )
            if current:
                index = self.profile.findData(current)
                if index >= 0:
                    self.profile.setCurrentIndex(index)
        except Exception as exc:
            self.status.setText(f"تعذر تحميل مكتبة الأنماط: {exc}")


    def show_ai_dashboard(self):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout
        from ai_dashboard import build_dashboard_summary
        from style_learning import load_style_library
        dialog = QDialog(self)
        dialog.setWindowTitle("لوحة الذكاء الاصطناعي")
        dialog.resize(650, 560)
        layout = QVBoxLayout(dialog)
        view = QTextEdit()
        view.setReadOnly(True)
        def refresh_report():
            summary = build_dashboard_summary(load_style_library())
            lines = [
                "لوحة متابعة الذكاء الاصطناعي الصغير",
                "================================",
                f"عدد أساليب التنسيق: {summary['profile_count']}",
                f"إجمالي النماذج: {summary['total_examples']}",
                f"الأساليب ذات الشبكة المدربة: {summary['trained_profiles']}",
                ""
            ]
            for item in summary["profiles"]:
                lines.extend([
                    f"الأسلوب: {item['name']}",
                    f"النماذج المحفوظة: {item['example_count']}",
                    f"حالة الشبكة: {item['status']}",
                    f"عينات الشبكة: {item['neural_samples']}",
                    f"خطأ التدريب MSE: {item['loss']}",
                    f"دقة التصنيف الدلالي: {item['semantic_accuracy']}",
                    f"آخر تدريب: {item['trained_at']}", ""
                ])
            lines.extend([
                "ملاحظة: خطأ MSE ليس نسبة دقة. الشبكة الصغيرة تتوقع قيم التنسيق، لذلك لا نحسب لها دقة تصنيف.",
                "يلزم 4 نماذج صالحة على الأقل لتدريبها."
            ])
            view.setPlainText("\n".join(lines))
        refresh_report()
        layout.addWidget(view, 1)
        actions = QHBoxLayout()
        refresh = QPushButton("تحديث")
        refresh.clicked.connect(refresh_report)
        add = QPushButton("إضافة HTML وإعادة التدريب")
        add.clicked.connect(lambda: (dialog.accept(), self.add_examples_to_existing_profile()))
        close = QPushButton("إغلاق")
        close.clicked.connect(dialog.accept)
        actions.addWidget(refresh)
        actions.addWidget(add)
        actions.addWidget(close)
        layout.addLayout(actions)
        dialog.exec()

    def add_examples_to_existing_profile(self):
        from PySide6.QtWidgets import QInputDialog
        from style_learning import load_style_library
        library = load_style_library()
        if not library:
            QMessageBox.information(self, "لا توجد أساليب", "درّب أسلوبًا أولًا.")
            return
        name, ok = QInputDialog.getItem(
            self, "اختيار الأسلوب", "أضف النماذج إلى الأسلوب:", sorted(library), 0, False
        )
        if not ok:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "اختر نماذج HTML الجديدة", "", "HTML (*.html *.htm)"
        )
        if paths:
            self._run_training(paths, profile_name=name)

    def train_from_examples(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "اختر نماذج Word أو HTML المنسقة للتدريب", "",
            "نماذج المستندات (*.docx *.html *.htm);;Word (*.docx);;HTML (*.html *.htm);;All Files (*)"
        )
        if paths:
            self._run_training(paths)

    def train_from_html_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "اختر المجلد الرئيسي لنماذج HTML")
        if not folder:
            return
        root = Path(folder)
        paths = sorted([str(p) for p in root.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".htm")])
        if not paths:
            QMessageBox.information(self, "لا توجد نماذج", "لم يتم العثور على ملفات HTML أو HTM داخل المجلد أو مجلداته الفرعية.")
            return
        self._run_training(paths)

    def _run_training(self, paths, profile_name=None):
        from PySide6.QtWidgets import QInputDialog
        if profile_name is None:
            name, accepted = QInputDialog.getText(
                self, "اسم أسلوب التنسيق", "اكتب اسمًا للأسلوب (مثال: المكتبة العامة للتصميمات):"
            )
            if not accepted or not name.strip():
                return
        else:
            name = profile_name
        categories = [
            "تحديد تلقائي", "تقرير إداري", "مستند شؤون طلاب", "محضر اجتماع",
            "كشف بيانات", "مستند مالي", "خطاب رسمي", "مستند عام"
        ]
        category, category_ok = QInputDialog.getItem(
            self, "تصنيف نماذج التدريب",
            "اختر نوع المستند الذي تمثله النماذج المحددة (مهم للتعلم الدلالي):",
            categories, 0, False
        )
        if not category_ok:
            return
        document_type = None if category == "تحديد تلقائي" else category
        progress_dialog = None
        try:
            from style_learning import train_style_profile
            self.status.setText(f"جارٍ تجهيز {len(paths)} نموذج للتدريب...")
            progress_dialog = QProgressDialog(
                "جارٍ بدء تحليل النماذج...", "إلغاء التدريب", 0, len(paths), self
            )
            progress_dialog.setWindowTitle("تدريب مكتبة التنسيقات")
            progress_dialog.setWindowModality(Qt.WindowModal)
            progress_dialog.setMinimumDuration(0)
            progress_dialog.setValue(0)

            def report_training_progress(done, total, current_name, accepted, errors):
                progress_dialog.setMaximum(max(1, total))
                progress_dialog.setValue(done)
                progress_dialog.setLabelText(
                    f"الملف: {current_name}\n"
                    f"تمت معالجة: {done} من {total}\n"
                    f"النماذج المقبولة: {accepted} | المتعذرة: {errors}"
                )
                QApplication.processEvents()
                if progress_dialog.wasCanceled():
                    raise RuntimeError("تم إلغاء التدريب بناءً على طلب المستخدم.")

            profile = train_style_profile(
                paths, name.strip(), document_type=document_type,
                progress_callback=report_training_progress
            )
            progress_dialog.close()
            self.refresh_learned_profiles()
            index = self.profile.findData("learned:" + name.strip())
            if index >= 0:
                self.profile.setCurrentIndex(index)
            self.report.setPlainText(
                "اكتمل التدريب بالأمثلة\n"
                "-------------------------\n"
                f"اسم الأسلوب: {profile['label']}\n"
                f"عدد النماذج المقبولة: {profile['sample_count']}\n"
                f"مصادر التدريب: {profile.get('source_types', {})}\n"
                f"الخط: {profile['font_name']}\n"
                f"حجم النص: {profile['font_size']}\n"
                f"حجم العنوان: {profile['title_size']}\n"
                f"حجم العناوين الفرعية: {profile['heading_size']}\n"
                f"الهوامش: {profile['margin']} سم\n"
                f"اللون الرئيسي: {profile['accent']}\n"
                f"توزيع أنواع النماذج: {profile['document_types']}\n"
                f"حالة الشبكة العصبية: {'تم التدريب' if profile.get('neural_training', {}).get('available') else 'تحتاج 4 نماذج صالحة على الأقل'}\n"
                f"خوارزمية التعلم: {profile.get('neural_training', {}).get('algorithm', 'لم تبدأ')}\n"
                f"عدد عينات الشبكة: {profile.get('neural_training', {}).get('sample_count', 0)}\n"
                f"عدد دورات التدريب: {profile.get('neural_training', {}).get('epochs', 0)}\n"
                f"خطأ إعادة البناء: {profile.get('neural_training', {}).get('loss', 'غير متاح')}\n"
                f"حالة التصنيف الدلالي: {'تم التدريب' if profile.get('semantic_training', {}).get('available') else 'ينتظر عينات مصنفة كافية'}\n"
                f"فئات التصنيف: {profile.get('semantic_training', {}).get('labels', [])}\n"
                f"عينات التصنيف: {profile.get('semantic_training', {}).get('sample_count', 0)}\n"
                f"عينات النص المحتفظ بها للتعلم الدلالي: {profile.get('semantic_text_samples_retained', 0)}\n"
                f"حد الاحتفاظ لكل فئة: {profile.get('semantic_text_samples_per_category_limit', 64)}\n"
                f"خطأ التصنيف: {profile.get('semantic_training', {}).get('loss', 'غير متاح')}\n"
                f"عينات الاختبار المنفصلة: {profile.get('semantic_training', {}).get('validation_count', 0)}\n"
                f"دقة الاختبار المنفصل: {profile.get('semantic_training', {}).get('validation_accuracy', 'غير متاحة')}\n\n"
                "تم حفظ أوزان الشبكات محليًا. درّب كل فئة على نماذجها المنسقة، مع استخدام الاسم نفسه للمكتبة."
            )
            self.status.setText("تم حفظ أسلوب التنسيق المتعلم بنجاح.")
            QMessageBox.information(
                self, "اكتمل التدريب",
                f"تم تحليل {profile['sample_count']} نموذج وحفظ الأسلوب: {profile['label']}"
            )
        except Exception as exc:
            if progress_dialog is not None:
                progress_dialog.close()
            QMessageBox.critical(self, "تعذر التدريب", str(exc))
            self.status.setText("تعذر إنشاء أسلوب من النماذج المحددة.")

    def import_html_document(self):
        html_path, _ = QFileDialog.getOpenFileName(
            self, "اختيار ملف HTML لاستيراده إلى Word", "",
            "HTML Documents (*.html *.htm)"
        )
        if not html_path:
            return
        try:
            self.progress.setValue(15)
            self.status.setText("جارٍ قراءة HTML وتحويل العناوين والقوائم والجداول...")
            QApplication.processEvents()
            source = Path(html_path)
            out_dir = source.parent / "WordAI_Output"
            out_dir.mkdir(exist_ok=True)
            destination = out_dir / (source.stem + "_from_html.docx")
            counter = 2
            while destination.exists():
                destination = out_dir / (source.stem + f"_from_html_{counter}.docx")
                counter += 1
            from html_pipeline import import_styled_html_to_docx
            result = import_styled_html_to_docx(source, destination, rtl=True)
            self.progress.setValue(100)
            self.status.setText(f"تم استيراد HTML إلى Word: {destination}")
            self.report.setPlainText(
                "نتيجة استيراد HTML إلى Word\n"
                "-------------------------\n"
                f"الفقرات والعناوين: {result['paragraphs']}\n"
                f"القوائم: {result['list_items']}\n"
                f"الجداول: {result['tables']}\n"
                f"ملف Word الناتج: {destination}\n\n"
                + ("\n".join(result["warnings"]) if result["warnings"] else "تم الاستيراد دون تحذيرات.")
            )
            QMessageBox.information(self, "اكتمل الاستيراد", f"تم إنشاء ملف Word:\n{destination}")
        except Exception as exc:
            self.progress.setValue(0)
            self.status.setText("تعذر استيراد ملف HTML.")
            QMessageBox.critical(self, "خطأ استيراد HTML", str(exc))

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "اختيار مستند Word", "", "Word Documents (*.docx)")
        if path:
            self.source = path
            self.last_output = None
            self.last_html_output = None
            self.open_html_btn.setEnabled(False)
            self.last_analysis = None
            self.path.setText(path)
            self.run_btn.setEnabled(True)
            self.preview_before_btn.setEnabled(True)
            self.preview_after_btn.setEnabled(False)
            self.analyze_btn.setEnabled(True)
            self.suggestion_btn.setEnabled(False)
            self.export_csv_btn.setEnabled(False)
            self.rebuild_btn.setEnabled(False)
            self.status.setText("تم اختيار الملف. اضغط تحليل وتنسيق.")

    def run_format(self):
        if not self.source:
            return
        try:
            self.progress.setValue(20)
            src = Path(self.source)
            out_dir = src.parent / "WordAI_Output"
            out_dir.mkdir(exist_ok=True)
            from smart_engine import unique_output_path
            destination = unique_output_path(out_dir, src.stem)
            self.status.setText("جارٍ تحليل المستند وتنسيقه...")
            QApplication.processEvents()
            stats = format_document(self.source, destination, self.rtl.isChecked(), self.tables.isChecked(), self.convert_tables.isChecked(), self.profile.currentData())
            self.progress.setValue(100)
            self.last_output = str(destination)
            self.last_html_output = stats.get("html_output")
            self.preview_after_btn.setEnabled(True)
            self.open_html_btn.setEnabled(bool(self.last_html_output and Path(self.last_html_output).exists()))
            self.status.setText(f"اكتمل التنسيق: {destination}")
            self.report.setPlainText(
                f"نتيجة المعالجة\n"
                f"-------------------------\n"
                f"الفقرات: {stats['paragraphs']}\n"
                f"العناوين التي تم التعرف عليها: {stats['headings']}\n"
                f"الجداول: {stats['tables']}\n"
                f"العناصر الشبيهة بالقوائم: {stats['list_items']}\n"
                f"الفقرات المحولة إلى جداول: {stats['converted_paragraphs']}\n"
                f"نوع المستند المتوقع: {stats['document_type']}\n"
                f"توقع الشبكة العصبية: {stats.get('semantic_prediction', {}).get('document_type', 'لم يتوفر تصنيف مدرب')}\n"
                f"درجة ثقة التصنيف: {stats.get('semantic_prediction', {}).get('confidence', 'غير متاحة')}\n"
                f"قالب التنسيق: {stats['style_profile']}\n"
                f"أقرب نموذج تصميم: {stats.get('matched_example') or 'استخدم متوسط الفئة'}\n"
                f"درجة تشابه بنية المستند: {stats.get('structure_match_score') if stats.get('structure_match_score') is not None else 'غير متاحة'}\n"
                f"مساعد الذكاء الاصطناعي الصغير: {'تم استخدام توقعاته' if stats.get('format_ai', {}).get('applied') else 'غير مدرب أو لم تتوفر بيانات كافية'}\\n"
                f"مقارنة النص بعد الحفظ: {'مطابق' if stats['content_verified'] else 'يحتاج مراجعة'}\n"
                f"تقييم جودة التنسيق: {stats.get('quality_report', {}).get('score', 'غير متاح')}/100 "
                f"({stats.get('quality_report', {}).get('label', 'غير متاح')})\n"
                f"فحوصات الجودة:\n" +
                "\n".join(
                    f"- {item['name']}: {item['score']}%"
                    for item in stats.get('quality_report', {}).get('checks', [])
                ) + "\n" +
                "توصيات التحسين:\n" +
                "\n".join(
                    f"- [{item['severity']}] {item['title']}: {item['detail']}"
                    for item in stats.get('quality_report', {}).get('recommendations', [])
                ) + "\n\n" +
                f"ملف Word الناتج:\n{destination}\n"
                f"ملف HTML المنسق:\n{stats.get('html_output') or 'تعذر إنشاؤه'}\n\n"
                "ملاحظات المحرك:\n" + "\n".join(stats["warnings"]) + "\n\n"
                "لم تتم إعادة كتابة الأسماء أو الأرقام."
            )
            QMessageBox.information(self, "اكتمل", f"تم إنشاء الملف:\n{destination}")
        except Exception as e:
            self.progress.setValue(0)
            QMessageBox.critical(self, "خطأ", f"تعذر تنسيق الملف:\n{e}")
            self.status.setText("حدث خطأ أثناء المعالجة.")



    def analyze_structure(self):
        if not self.source:
            return
        try:
            from smart_engine import analyze_document_structure, render_suggestion_preview
            self.status.setText("جارٍ تحليل حقول المستند...")
            QApplication.processEvents()
            self.last_analysis = analyze_document_structure(self.source)
            preview_dir = Path(tempfile.gettempdir()) / "WordAIFormatterPreview"
            preview_dir.mkdir(exist_ok=True)
            html_path = preview_dir / "suggested-structure.html"
            html_path.write_text(render_suggestion_preview(self.last_analysis), encoding="utf-8")
            webbrowser.open(html_path.resolve().as_uri())
            self.suggestion_btn.setEnabled(bool(self.last_analysis["records"]))
            self.export_csv_btn.setEnabled(bool(self.last_analysis["records"]))
            self.rebuild_btn.setEnabled(bool(self.last_analysis["records"]))
            self.report.setPlainText(
                "تحليل بنية المستند\n"
                "-------------------------\n"
                f"نوع المستند: {self.last_analysis['document_type']}\n"
                f"مجموعات البيانات المرشحة: {self.last_analysis['candidate_count']}\n"
                f"سجلات من الفقرات: {self.last_analysis['paragraph_record_count']}\n"
                f"سجلات من الجداول: {self.last_analysis['table_record_count']}\n"
                f"تكرارات محتملة: {self.last_analysis['duplicate_count']}\n"
                f"سجلات بها حقول ناقصة: {self.last_analysis['records_with_missing_fields']}\n"
                f"الحقول المكتشفة: {', '.join(self.last_analysis['headers']) or 'لا توجد'}\n\n"
                "الملاحظات:\n" + "\n".join(self.last_analysis["warnings"])
            )
            self.status.setText("اكتمل التحليل. راجع الاقتراح في المتصفح قبل إنشاء النسخة.")
        except Exception as exc:
            QMessageBox.critical(self, "تعذر تحليل المستند", str(exc))



    def review_and_rebuild(self):
        if not self.last_analysis or not self.last_analysis.get("records"):
            return
        try:
            from PySide6.QtWidgets import QDialog, QTableWidget, QTableWidgetItem, QVBoxLayout, QDialogButtonBox
            from smart_engine import create_rebuilt_document, unique_output_path
            headers = list(self.last_analysis["headers"])
            records = self.last_analysis["records"]
            dialog = QDialog(self)
            dialog.setWindowTitle("مراجعة بيانات الطلاب قبل إعادة البناء")
            dialog.resize(1050, 620)
            layout = QVBoxLayout(dialog)
            note = QLabel("راجع القيم وعدّل الخلايا مباشرة قبل إنشاء المستند الجديد. لا يتم تعديل ملف المصدر.")
            note.setWordWrap(True)
            layout.addWidget(note)
            grid = QTableWidget(len(records), len(headers))
            grid.setHorizontalHeaderLabels(headers)
            grid.setLayoutDirection(Qt.RightToLeft)
            for row_index, record in enumerate(records):
                for col_index, header in enumerate(headers):
                    value = str(record.get("fields", {}).get(header, ""))
                    item = QTableWidgetItem(value)
                    grid.setItem(row_index, col_index, item)
            grid.resizeColumnsToContents()
            layout.addWidget(grid, 1)
            controls = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
            controls.button(QDialogButtonBox.Save).setText("اعتماد المراجعة وإنشاء Word")
            controls.button(QDialogButtonBox.Cancel).setText("إلغاء")
            controls.accepted.connect(dialog.accept)
            controls.rejected.connect(dialog.reject)
            layout.addWidget(controls)
            if dialog.exec() != QDialog.Accepted:
                return

            reviewed = {
                "headers": headers,
                "records": [
                    {"fields": {
                        header: (grid.item(row_index, col_index).text()
                                 if grid.item(row_index, col_index) else "")
                        for col_index, header in enumerate(headers)
                    }}
                    for row_index in range(len(records))
                ],
            }
            out_dir = Path(self.source).parent / "WordAI_Output"
            destination = unique_output_path(out_dir, Path(self.source).stem + "_rebuilt")
            result = create_rebuilt_document(destination, reviewed, Path(self.source).name)
            self.last_output = result["path"]
            self.preview_after_btn.setEnabled(True)
            self.status.setText("تم إنشاء المستند الجديد من البيانات التي راجعتها.")
            QMessageBox.information(
                self, "اكتملت إعادة البناء",
                f"عدد السجلات: {result['records']}\nعدد الحقول: {result['headers']}\nالملف: {result['path']}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "تعذرت إعادة بناء المستند", str(exc))

    def export_analysis_csv(self):
        if not self.last_analysis or not self.last_analysis.get("records"):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "تصدير بيانات الطلاب", "student_analysis.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            headers = self.last_analysis["headers"]
            with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
                writer.writeheader()
                for record in self.last_analysis["records"]:
                    writer.writerow(record["fields"])
            QMessageBox.information(self, "اكتمل التصدير", f"تم حفظ {len(self.last_analysis['records'])} سجلًا:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "تعذر التصدير", str(exc))

    def create_suggestion(self):
        if not self.source or not self.last_analysis:
            return
        try:
            from smart_engine import create_suggestion_copy, unique_output_path
            out_dir = Path(self.source).parent / "WordAI_Output"
            candidate = unique_output_path(out_dir, Path(self.source).stem + "_suggestion")
            result = create_suggestion_copy(self.source, candidate, self.last_analysis)
            self.status.setText("تم إنشاء نسخة الاقتراح دون تغيير الملف الأصلي.")
            QMessageBox.information(
                self, "اكتمل إنشاء الاقتراح",
                f"عدد السجلات: {result['records']}\nالحقول: {result['headers']}\nالملف: {result['path']}"
            )
            self.last_output = result["path"]
            self.preview_after_btn.setEnabled(True)
        except Exception as exc:
            QMessageBox.critical(self, "تعذر إنشاء الاقتراح", str(exc))

    def _show_preview(self, path, title):
        if not path or not Path(path).exists():
            QMessageBox.warning(self, "المعاينة", "لم يتم العثور على ملف صالح للمعاينة.")
            return
        try:
            from smart_engine import render_docx_preview
            preview_dir = Path(tempfile.gettempdir()) / "WordAIFormatterPreview"
            preview_dir.mkdir(exist_ok=True)
            html_path = preview_dir / (("original" if title == "معاينة المستند الأصلي" else "formatted") + ".html")
            html_path.write_text(render_docx_preview(path, title), encoding="utf-8")
            webbrowser.open(html_path.resolve().as_uri())
        except Exception as exc:
            QMessageBox.critical(self, "تعذر عرض المعاينة", str(exc))

    def preview_original(self):
        self._show_preview(self.source, "معاينة المستند الأصلي")

    def preview_formatted(self):
        self._show_preview(self.last_output, "معاينة المستند الناتج")

    def open_html_output(self):
        if self.last_html_output and Path(self.last_html_output).exists():
            webbrowser.open(Path(self.last_html_output).resolve().as_uri())
        else:
            QMessageBox.warning(self, "نسخة HTML", "لم يتم إنشاء نسخة HTML لهذا المستند.")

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
