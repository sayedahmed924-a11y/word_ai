import tempfile
import unittest
from pathlib import Path
from docx import Document

from smart_engine import format_smart_document


class ArticleFormattingIntegrationTests(unittest.TestCase):
    def test_article_roles_reach_formatter_and_preserve_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "article.docx"
            output = Path(tmp) / "article_formatted.docx"
            doc = Document()
            original = [
                "أهمية القراءة في بناء المجتمع",
                "كيف تسهم القراءة في تطوير الإنسان",
                "تعد القراءة من أهم الوسائل التي تساعد الإنسان على اكتساب المعرفة وتوسيع مداركه.",
                "تنبيه: يجب التأكد من صحة المصادر قبل النشر.",
                "وفي الختام، يتضح أن القراءة أساس مهم لتقدم المجتمعات."
            ]
            for value in original:
                doc.add_paragraph(value)
            doc.save(source)

            report = format_smart_document(source, output)
            self.assertIn("article_intelligence", report)
            self.assertEqual(report["article_intelligence"]["analyzer"], "arabic_article_intelligence_v1")
            self.assertTrue(report["content_verified"])
            formatted = Document(output)
            self.assertEqual([p.text for p in formatted.paragraphs[:len(original)]], original)

    def test_semantic_roles_are_applied_in_word_without_text_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"semantic.docx"
            output=Path(tmp)/"semantic_formatted.docx"
            doc=Document()
            original=[
                "دليل التعليم",
                "يقصد بالتعليم اكتساب المعرفة وتنمية المهارات.",
                "يجب على الطالب تقديم الطلب قبل الموعد المحدد.",
                "لذلك تتحسن جودة العملية التعليمية."
            ]
            for value in original:
                doc.add_paragraph(value)
            doc.save(source)
            report=format_smart_document(source,output,style_profile="general")
            self.assertTrue(report["content_verified"])
            self.assertIn("semantic_formatting",report)
            formatted=Document(output)
            self.assertEqual([p.text for p in formatted.paragraphs[:len(original)]],original)
            self.assertTrue(report["semantic_formatting"]["suggestions"])
            self.assertTrue(report["semantic_formatting"]["applied"])
