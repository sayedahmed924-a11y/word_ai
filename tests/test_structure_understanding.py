import unittest
from unittest.mock import patch
from structure_understanding import classify_paragraphs

class ParagraphRoleTests(unittest.TestCase):
    def test_title_and_heading_context(self):
        rows = classify_paragraphs([
            "تقرير متابعة أعمال الإدارة",
            "مقدمة",
            "يهدف هذا التقرير إلى توضيح ما تم إنجازه خلال العام.",
        ])["paragraphs"]
        self.assertEqual(rows[0]["role"], "title")
        self.assertEqual(rows[1]["role"], "heading")
        self.assertEqual(rows[2]["role"], "paragraph")

    def test_bullets_and_numbered_items(self):
        rows = classify_paragraphs(["• مراجعة الملفات", "٢- اعتماد النتائج"])["paragraphs"]
        self.assertEqual(rows[0]["role"], "bullet_item")
        self.assertEqual(rows[1]["role"], "numbered_item")

    def test_repeated_fields_are_table_candidates(self):
        rows = classify_paragraphs([
            "اسم الطالب: أحمد محمد",
            "الرقم الجامعي: 12345",
            "القسم: بترول",
        ])["paragraphs"]
        self.assertTrue(all(row["role"] == "table_row_candidate" for row in rows), repr(rows))

    def test_implicit_list_and_caption_detection(self):
        rows = classify_paragraphs([
            "مراجعة الطلبات",
            "فحص المستندات",
            "اعتماد النتيجة",
            "جدول رقم ٢",
        ])["paragraphs"]
        self.assertTrue(all(rows[i]["role"] == "implicit_list_item" for i in range(3)), repr(rows))
        self.assertEqual(rows[3]["role"], "caption")

    def test_user_correction_is_learned_without_storing_text(self):
        import tempfile
        from pathlib import Path
        from structure_understanding import record_role_correction
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "roles.json"
            private_text = "صياغة خاصة لا يجب حفظها كنص"
            previous = "نص الجوار السابق"
            following = "نص الجوار اللاحق"
            saved = record_role_correction(
                private_text, "heading", path,
                previous=previous, following=following,
            )
            self.assertEqual(saved["examples"], 1)
            stored = path.read_text(encoding="utf-8")
            self.assertNotIn(private_text, stored)
            self.assertNotIn(previous, stored)
            self.assertNotIn(following, stored)
            result = classify_paragraphs(
                [previous, private_text, following], feedback_path=path
            )
            self.assertEqual(result["paragraphs"][1]["role"], "heading")
            self.assertEqual(result["learned_corrections_applied"], 1)

    def test_correction_learns_from_neighbouring_paragraph_context(self):
        import tempfile
        from pathlib import Path
        from structure_understanding import record_role_correction
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "context_roles.json"
            target = "تنبيه إداري هام"
            previous = "مقدمة دليل شؤون الطلاب"
            following = "يرجى مراجعة جميع المستندات قبل الاعتماد النهائي."
            record_role_correction(
                target, "heading", path,
                previous=previous, following=following,
            )
            matching = classify_paragraphs(
                [previous, target, following], feedback_path=path
            )["paragraphs"][1]
            self.assertEqual(matching["role"], "heading")
            self.assertIn("سياقها السابق واللاحق", matching["reason"])
            different_context = classify_paragraphs(
                ["جدول درجات الفصل الدراسي", target, "الرقم الجامعي: 123456"],
                feedback_path=path,
            )["paragraphs"][1]
            self.assertNotIn("سياقها السابق واللاحق", different_context["reason"])

    def test_paragraph_text_is_not_modified(self):
        source = ["  الطالب: أحمد  ", "هذه جملة طويلة تشرح سبب الطلب وتفاصيله."]
        classify_paragraphs(source)
        self.assertEqual(source, ["  الطالب: أحمد  ", "هذه جملة طويلة تشرح سبب الطلب وتفاصيله."])

    def test_onnx_specialist_resolves_only_ambiguous_paragraphs(self):
        with patch("structure_understanding._predict_onnx_role",
                   return_value={"role": "heading", "confidence": 0.96, "source": "onnx_int8"}) as model:
            rows = classify_paragraphs([
                "هذه فقرة طويلة يمكن أن تكون عنوانًا أو نصًا عاديًا.",
                "• عنصر قائمة واضح",
            ])["paragraphs"]
        self.assertEqual(rows[0]["role"], "heading")
        self.assertEqual(rows[0]["source"], "onnx_int8")
        self.assertEqual(rows[1]["role"], "bullet_item")
        self.assertEqual(model.call_count, 1)

    def test_onnx_low_confidence_keeps_safe_rule_fallback(self):
        with patch("structure_understanding._predict_onnx_role",
                   return_value={"role": "heading", "confidence": 0.51}):
            rows = classify_paragraphs([
                "هذه فقرة طويلة تشرح تفاصيل الموضوع وتعرض معلومات متعددة."
            ])["paragraphs"]
        self.assertEqual(rows[0]["role"], "paragraph")


    def test_latest_correction_replaces_conflicting_old_label(self):
        import tempfile
        from pathlib import Path
        from structure_understanding import record_role_correction
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "roles.json"
            text = "عنوان إداري مختصر"
            previous = "بيانات التقرير"
            following = "تفاصيل الإجراء الإداري"
            first = record_role_correction(text, "paragraph", path, previous, following)
            second = record_role_correction(text, "heading", path, previous, following)
            self.assertEqual(first["examples"], 1)
            self.assertEqual(second["examples"], 1)
            self.assertTrue(second["replaced_existing"])
            result = classify_paragraphs(
                [previous, text, following], feedback_path=path, use_onnx=False
            )
            self.assertEqual(result["paragraphs"][1]["role"], "heading")
            self.assertEqual(result["learned_corrections_applied"], 1)

    def test_learning_summary_exposes_counts_not_document_text(self):
        import tempfile
        from pathlib import Path
        from structure_understanding import record_role_correction, get_role_learning_summary
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "roles.json"
            secret = "اسم طالب سري لا يجب حفظه"
            record_role_correction(secret, "heading", path)
            summary = get_role_learning_summary(path)
            self.assertEqual(summary["examples"], 1)
            self.assertEqual(summary["roles"]["heading"], 1)
            self.assertNotIn(secret, str(summary))
            self.assertIn("بصمات رقمية", summary["privacy"])

if __name__ == "__main__":
    unittest.main()
