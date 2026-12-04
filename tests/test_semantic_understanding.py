import unittest

import semantic_learning as semantic


class ArabicUnderstandingTests(unittest.TestCase):
    def test_arabic_normalization_handles_alef_and_diacritics(self):
        self.assertEqual(
            semantic.normalize_arabic("إجْرَاءَاتُ الطُّلّاب"),
            semantic.normalize_arabic("اجراءات الطلاب"),
        )

    def test_feature_vector_is_fixed_and_finite(self):
        vector = semantic.text_vector("بيان حالة الطالب والرقم الجامعي")
        self.assertEqual(len(vector), semantic.FEATURES)
        self.assertTrue(all(isinstance(value, float) for value in vector))

    def test_rule_understanding_distinguishes_common_documents(self):
        self.assertEqual(
            semantic.infer_document_type("محضر اجتماع اللجنة والحضور وجدول الأعمال"),
            "محضر اجتماع",
        )
        self.assertEqual(
            semantic.infer_document_type("إجمالي الرسوم والمدفوع والمتبقي بالجنيه"),
            "مستند مالي",
        )
        self.assertEqual(
            semantic.infer_document_type("السيد الأستاذ تحية طيبة وبعد نحيط سيادتكم"),
            "خطاب رسمي",
        )

    def test_classifier_returns_review_signal_and_evidence(self):
        samples = []
        examples = {
            "تقرير إداري": [
                "تقرير متابعة الإجراءات والنتائج والتوصيات",
                "ملخص التقرير الإداري ومقدمة النتائج والخاتمة",
            ],
            "مستند شؤون طلاب": [
                "بيانات الطالب والفرقة والقسم وحالة القيد",
                "شؤون الطلاب والرقم الجامعي والنتيجة الدراسية",
            ],
        }
        for label, texts in examples.items():
            samples.extend({"document_type": label, "training_text": value} for value in texts)
        trained = semantic.train_classifier(samples, epochs=2)
        self.assertTrue(trained["available"])
        prediction = semantic.predict_classifier(trained, "تقرير النتائج والتوصيات والإجراءات")
        self.assertIn(prediction["document_type"], examples)
        self.assertIn("needs_review", prediction)
        self.assertIn("evidence", prediction)


if __name__ == "__main__":
    unittest.main()
