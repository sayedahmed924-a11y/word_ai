import tempfile
import unittest
from pathlib import Path

from docx import Document
from smart_engine import format_smart_document


class SmartEngineTitleTests(unittest.TestCase):
    def test_opening_sentence_is_not_forced_into_title_style(self):
        source_doc = Document()
        opening = source_doc.add_paragraph(
            "توضح هذه الفقرة الهدف من المستند وتعرض خلفية الموضوع بصورة مختصرة ومباشرة."
        )
        source_doc.add_paragraph("وتستكمل الفقرة التالية شرح التفاصيل والإجراءات المطلوبة.")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.docx"
            output = Path(directory) / "output.docx"
            source_doc.save(source)
            report = format_smart_document(source, output, style_profile="official")
            result = Document(output)
            self.assertTrue(report["content_verified"])
            self.assertEqual(result.paragraphs[0].text, opening.text)
            self.assertEqual(result.paragraphs[0].runs[0].font.size.pt, 12)


if __name__ == "__main__":
    unittest.main()
