import unittest
from structure_understanding import classify_paragraphs

class StructureLinguisticIntegrationTests(unittest.TestCase):
    def test_linguistic_analysis_is_attached_to_each_nonempty_paragraph(self):
        report = classify_paragraphs([
            "مقدمة",
            "يرجى تقديم الطلب بسبب استكمال المستندات.",
            "وبالتالي يتم اعتماد النتيجة.",
        ])
        rows = report["paragraphs"]
        self.assertIn("linguistic_analysis", rows[0])
        self.assertEqual(rows[1]["linguistic_analysis"]["sentence_type"], "instruction")
        functions = report["linguistic_function_counts"]
        self.assertGreaterEqual(functions.get("cause", 0), 1)
        self.assertGreaterEqual(functions.get("effect", 0), 1)

if __name__ == "__main__":
    unittest.main()
