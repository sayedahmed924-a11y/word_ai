import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor

from style_learning import train_style_profile, get_learned_profile, load_style_library


class StyleLearningTests(unittest.TestCase):
    def test_learns_profile_from_multiple_docx_examples_and_persists_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "first.docx", root / "second.docx"
            for path, size, title_size in ((first, 12, 20), (second, 14, 22)):
                doc = Document()
                p = doc.add_paragraph("عنوان المستند")
                p.runs[0].font.size = Pt(title_size)
                p.runs[0].font.color.rgb = RGBColor(20, 80, 120)
                body = doc.add_paragraph("نص تجريبي للتنسيق")
                body.runs[0].font.size = Pt(size)
                body.runs[0].font.name = "Arial"
                doc.add_table(rows=1, cols=2).cell(0, 0).text = "الاسم"
                doc.save(path)
            library_path = root / "styles.json"
            profile = train_style_profile([first, second], "شؤون الطلاب", library_path)
            self.assertEqual(profile["sample_count"], 2)
            self.assertEqual(profile["font_size"], 13)
            self.assertEqual(profile["title_size"], 21)
            self.assertIn("شؤون الطلاب", load_style_library(library_path))
            applied = get_learned_profile("شؤون الطلاب", library_path)
            self.assertEqual(applied["font_size"], 13)
            self.assertEqual(applied["accent"], (20, 80, 120))

    def test_rejects_empty_training_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                train_style_profile([], "empty", Path(tmp) / "styles.json")


if __name__ == "__main__":
    unittest.main()
