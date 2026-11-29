import unittest

from style_learning import _build_training_report


class TrainingReportTests(unittest.TestCase):
    def test_report_counts_mixed_html_and_docx_samples(self):
        samples = [
            {
                "source": "official.html",
                "source_type": "HTML",
                "document_type": "تقرير إداري",
                "font_name": "Tahoma",
                "font_size": 12,
                "accent": [20, 80, 120],
                "structure": {
                    "paragraph_count": 4,
                    "table_count": 1,
                    "heading_count": 2,
                    "image_count": 1,
                    "text_length": 250,
                },
            },
            {
                "source": "minutes.docx",
                "source_type": "DOCX",
                "document_type": "محضر اجتماع",
                "font_name": "Arial",
                "font_size": 11,
                "structure": {
                    "paragraph_count": 8,
                    "table_count": 2,
                    "heading_count": 3,
                    "image_count": 0,
                    "text_length": 500,
                },
            },
        ]
        report = _build_training_report(samples, ["broken.html: invalid CSS"], 3)
        self.assertEqual(report["files_total"], 3)
        self.assertEqual(report["files_accepted"], 2)
        self.assertEqual(report["files_rejected"], 1)
        self.assertEqual(report["source_types"], {"HTML": 1, "DOCX": 1})
        self.assertTrue(report["mixed_sources"])
        self.assertEqual(report["samples"][0]["image_count"], 1)
        self.assertEqual(report["rejected_files"], ["broken.html: invalid CSS"])
        self.assertEqual(report["feature_coverage"]["typography"]["samples"], 2)


if __name__ == "__main__":
    unittest.main()
