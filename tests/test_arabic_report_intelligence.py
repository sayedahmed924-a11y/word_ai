import unittest
from arabic_report_catalog import REPORT_CATALOG, get_report_profile
from arabic_report_intelligence import classify_report, normalize_arabic

class ArabicReportIntelligenceTests(unittest.TestCase):
    def test_catalog_has_broad_coverage(self):
        self.assertGreaterEqual(len(REPORT_CATALOG), 25)
        self.assertIn("تقرير مالي", REPORT_CATALOG)
        self.assertIn("تقرير بحثي", REPORT_CATALOG)

    def test_profile_is_rtl(self):
        profile = get_report_profile("تقرير إداري")
        self.assertTrue(profile["style"]["rtl"])
        self.assertIn("التوصيات", profile["sections"])

    def test_normalization(self):
        self.assertEqual(normalize_arabic("إِدَارَةُ الطُّلّاب"), normalize_arabic("ادارة الطلاب"))

    def test_unknown_text_requests_review(self):
        result = classify_report("نص قصير لا يحدد نوع التقرير")
        self.assertTrue(result["needs_review"])
        self.assertFalse(result["content_modified"])

    def test_report_detection(self):
        result = classify_report("تقرير مالي الإيرادات المصروفات الأرصدة الانحرافات والتوصيات")
        self.assertIn(result["report_type"], ("تقرير مالي", "مستند عام"))
        self.assertFalse(result["content_modified"])

if __name__ == "__main__":
    unittest.main()
