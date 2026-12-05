"""PySide6 desktop learning center for Word AI. Run: python learning_center.py."""
from __future__ import annotations
import json
import sys
from pathlib import Path

def format_status_text(status):
    lines = ["مكتبات التنسيق المتعلمة: " + str(status.get("profile_count", 0)), ""]
    for item in status.get("profiles", []):
        lines.extend([
            "• " + str(item.get("name", "بدون اسم")),
            "  عدد النماذج: " + str(item.get("sample_count", 0)),
            "  أنواع المصادر: " + json.dumps(item.get("source_types", {}), ensure_ascii=False),
            "  أنواع المستندات: " + json.dumps(item.get("document_types", {}), ensure_ascii=False),
            "  التدريب الإحصائي: " + str(item.get("training_method", "غير محدد")),
            "  النموذج العصبي: " + ("متاح" if item.get("neural_training", {}).get("available") else "غير متاح"),
            "  التصنيف الدلالي: " + ("متاح" if item.get("semantic_training", {}).get("available") else "غير متاح"), "",
        ])
    lines.extend(["حالة التعلم من التصحيحات:", ""])
    for dimension, values in status.get("feedback_dimensions", {}).items():
        lines.append(
            f"• {dimension}: موافقات {values.get('approved_examples', 0)}، "
            f"تصحيحات {values.get('correction_examples', 0)}، "
            f"التخصيص {'نشط' if values.get('active') else 'يحتاج أمثلة إضافية'}"
        )
    if not status.get("profiles"):
        lines.append("لم يتم إنشاء مكتبات تدريب بعد. اختر مجلد النماذج وابدأ التدريب.")
    return "\n".join(lines)

def run_learning_center():
    try:
        from PySide6.QtCore import QObject, QThread, Signal, Slot
        from PySide6.QtWidgets import (
            QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
            QPushButton, QFileDialog, QProgressBar, QTextEdit, QMessageBox,
            QComboBox, QGroupBox, QFormLayout, QSpinBox,
        )
    except ImportError as exc:
        raise RuntimeError("مركز التعلم يحتاج PySide6. ثبّت المتطلبات بالأمر: pip install PySide6") from exc
    from learning_workflow import train_from_folder, get_learning_status

    class TrainingWorker(QObject):
        progress = Signal(int, str)
        finished = Signal(object)
        failed = Signal(str)
        def __init__(self, folder, name, library, document_type, max_files):
            super().__init__()
            self.folder, self.name, self.library = folder, name, library
            self.document_type, self.max_files = document_type, max_files
        @Slot()
        def run(self):
            try:
                def update(current, total, filename, successes, errors):
                    percent = int(current * 100 / max(1, total))
                    self.progress.emit(percent, f"{current}/{total} — {filename} (نماذج صالحة: {successes}، أخطاء: {errors})")
                result = train_from_folder(
                    self.folder, self.name, self.library or None,
                    self.document_type or None, max_files=self.max_files,
                    progress_callback=update,
                )
                self.finished.emit(result)
            except Exception as exc:
                self.failed.emit(str(exc))

    class LearningCenter(QDialog):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Word AI — مركز التعلم")
            self.resize(780, 680)
            self.thread = None
            self.worker = None
            self._build()
            self.refresh_status()
        def _build(self):
            root = QVBoxLayout(self)
            intro = QLabel("درّب مكتبة التنسيق من ملفات Word وHTML حقيقية، وتابع ما تعلمه النظام دون رفع الملفات إلى الإنترنت.")
            intro.setWordWrap(True)
            root.addWidget(intro)
            group = QGroupBox("إعدادات التدريب")
            form = QFormLayout(group)
            folder_row = QHBoxLayout()
            self.folder = QLineEdit()
            self.folder.setPlaceholderText("اختر مجلد ملفات DOCX وHTML")
            browse = QPushButton("اختيار مجلد…")
            browse.clicked.connect(self.choose_folder)
            folder_row.addWidget(self.folder, 1)
            folder_row.addWidget(browse)
            form.addRow("مجلد النماذج:", folder_row)
            self.profile = QLineEdit("المستندات الرسمية")
            form.addRow("اسم مكتبة التنسيق:", self.profile)
            self.document_type = QComboBox()
            self.document_type.setEditable(True)
            self.document_type.addItems(["", "تقرير إداري", "مستند شؤون طلاب", "محضر اجتماع", "كشف بيانات", "مستند مالي", "مستند عام"])
            form.addRow("نوع المستند (اختياري):", self.document_type)
            library_row = QHBoxLayout()
            self.library = QLineEdit()
            try:
                from style_learning import default_library_path
                self.library.setText(str(default_library_path()))
            except Exception:
                self.library.setPlaceholderText("اتركه فارغًا للمسار الافتراضي")
            library_browse = QPushButton("تحديد…")
            library_browse.clicked.connect(self.choose_library)
            library_row.addWidget(self.library, 1)
            library_row.addWidget(library_browse)
            form.addRow("ملف مكتبة الأنماط:", library_row)
            self.max_files = QSpinBox()
            self.max_files.setRange(1, 10000)
            self.max_files.setValue(1000)
            form.addRow("أقصى عدد ملفات:", self.max_files)
            root.addWidget(group)
            buttons = QHBoxLayout()
            self.train_button = QPushButton("بدء التدريب")
            self.train_button.clicked.connect(self.start_training)
            self.refresh_button = QPushButton("تحديث حالة التعلم")
            self.refresh_button.clicked.connect(self.refresh_status)
            buttons.addWidget(self.train_button)
            buttons.addWidget(self.refresh_button)
            root.addLayout(buttons)
            self.progress = QProgressBar()
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            root.addWidget(self.progress)
            self.progress_label = QLabel("جاهز")
            root.addWidget(self.progress_label)
            root.addWidget(QLabel("تقرير التدريب وحالة المكتبات:"))
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            root.addWidget(self.output, 1)
            note = QLabel("ملاحظة: جودة التدريب تعتمد على جودة النماذج. لا تضع ملفات الطلاب أو المستندات السرية في مكتبات عامة.")
            note.setWordWrap(True)
            root.addWidget(note)
        def choose_folder(self):
            selected = QFileDialog.getExistingDirectory(self, "اختر مجلد النماذج")
            if selected:
                self.folder.setText(selected)
        def choose_library(self):
            selected, _ = QFileDialog.getSaveFileName(self, "ملف مكتبة الأنماط", self.library.text(), "JSON (*.json)")
            if selected:
                self.library.setText(selected)
        def _set_busy(self, busy):
            self.train_button.setEnabled(not busy)
            self.refresh_button.setEnabled(not busy)
        def start_training(self):
            folder, name = self.folder.text().strip(), self.profile.text().strip()
            if not folder or not Path(folder).is_dir():
                QMessageBox.warning(self, "مجلد غير صالح", "اختر مجلدًا موجودًا.")
                return
            if not name:
                QMessageBox.warning(self, "اسم مطلوب", "اكتب اسم مكتبة التنسيق.")
                return
            self._set_busy(True)
            self.progress.setValue(0)
            self.progress_label.setText("جارٍ بدء التدريب…")
            self.thread = QThread(self)
            self.worker = TrainingWorker(
                folder, name, self.library.text().strip(),
                self.document_type.currentText().strip(), self.max_files.value(),
            )
            self.worker.moveToThread(self.thread)
            self.thread.started.connect(self.worker.run)
            self.worker.progress.connect(self.on_progress)
            self.worker.finished.connect(self.on_finished)
            self.worker.failed.connect(self.on_failed)
            self.worker.finished.connect(self.thread.quit)
            self.worker.failed.connect(self.thread.quit)
            self.thread.finished.connect(self.worker.deleteLater)
            self.thread.finished.connect(self.thread.deleteLater)
            self.thread.finished.connect(self._clear_worker)
            self.thread.start()
        @Slot(int, str)
        def on_progress(self, percent, message):
            self.progress.setValue(percent)
            self.progress_label.setText(message)
        @Slot(object)
        def on_finished(self, result):
            self.progress.setValue(100)
            self.progress_label.setText("اكتمل التدريب")
            self.output.setPlainText("اكتمل تدريب المكتبة بنجاح.\n\n" + json.dumps(result.get("report", {}), ensure_ascii=False, indent=2, default=str))
            self._set_busy(False)
            self.refresh_status()
        @Slot(str)
        def on_failed(self, message):
            self.progress_label.setText("تعذر إكمال التدريب")
            QMessageBox.critical(self, "خطأ أثناء التدريب", message)
            self._set_busy(False)
        @Slot()
        def _clear_worker(self):
            self.worker = None
            self.thread = None
        def refresh_status(self):
            try:
                status = get_learning_status(self.library.text().strip() or None)
                self.output.setPlainText(format_status_text(status))
            except Exception as exc:
                self.output.setPlainText("تعذر قراءة حالة التعلم: " + str(exc))

    app = QApplication.instance() or QApplication(sys.argv)
    window = LearningCenter()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(run_learning_center())
