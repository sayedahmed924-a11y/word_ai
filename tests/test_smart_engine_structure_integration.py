import tempfile
import unittest
from pathlib import Path
from docx import Document
from smart_engine import format_smart_document

class SmartEngineStructureIntegrationTests(unittest.TestCase):
    def test_smart_formatter_uses_structure_analysis_and_preserves_content(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.docx"
            destination = Path(folder) / "output.docx"
            doc = Document()
            doc.add_paragraph("تقرير متابعة الأعمال")
            doc.add_paragraph("مقدمة")
            doc.add_paragraph("يتناول هذا التقرير الأعمال التي تم تنفيذها خلال الفترة المحددة.")
            doc.add_paragraph("1- مراجعة البيانات")
            doc.add_paragraph("2- اعتماد النتائج")
            doc.add_paragraph("وتفضلوا بقبول فائق الاحترام")
            doc.save(source)

            before = [p.text for p in doc.paragraphs]
            result = format_smart_document(source, destination, style_profile="official")
            output = Document(destination)
            self.assertEqual([p.text for p in output.paragraphs], before)
            self.assertTrue(result["content_verified"])
            self.assertIn("document_structure_analysis", result)
            self.assertIn("structure_role_counts", result)
            self.assertGreaterEqual(result["structure_role_counts"].get("numbered_item", 0), 2)

if __name__ == "__main__":
    unittest.main()
