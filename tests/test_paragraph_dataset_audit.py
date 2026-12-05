import unittest

from training_library.audit_paragraph_dataset import ROLES, audit_payload


class ParagraphDatasetAuditTests(unittest.TestCase):
    def test_counts_human_and_synthetic_without_exposing_text(self):
        payload = {"examples": [
            {"role": "title", "features": ["a"], "synthetic": True, "text": "secret"},
            {"role": "title", "features": ["b"], "synthetic": False},
            {"role": "paragraph", "features": ["c"]},
            {"role": "unknown", "features": ["d"]},
            None,
        ]}
        report = audit_payload(payload)
        self.assertEqual(report["total_examples"], 5)
        self.assertEqual(report["valid_examples"], 3)
        self.assertEqual(report["invalid_examples"], 2)
        self.assertEqual(report["synthetic_examples"], 1)
        self.assertEqual(report["human_or_imported_examples"], 2)
        self.assertNotIn("secret", str(report))

    def test_detects_duplicates_and_missing_roles(self):
        row = {"role": "heading", "features": ["x"], "previous_features": []}
        report = audit_payload({"examples": [row, dict(row)]})
        self.assertEqual(report["duplicate_examples"], 1)
        self.assertFalse(report["all_roles_have_minimum_examples"])
        self.assertEqual(report["roles_ready_count"], 1)


if __name__ == "__main__":
    unittest.main()
