import unittest

from training_library.evaluate_paragraph_model import evaluate_examples


class FakePredictor:
    def __init__(self, mapping):
        self.mapping = mapping

    def predict_features(self, features, previous, following):
        return {"role": self.mapping.get(tuple(features), "paragraph")}


class HeldOutEvaluationTests(unittest.TestCase):
    def test_reports_accuracy_macro_f1_and_confusion_without_text(self):
        examples = [
            {"role": "title", "features": ["a"], "text": "private"},
            {"role": "title", "features": ["b"]},
            {"role": "paragraph", "features": ["c"]},
            {"role": "paragraph", "features": ["d"]},
        ]
        predictor = FakePredictor({("a",): "title", ("b",): "paragraph",
                                   ("c",): "paragraph", ("d",): "paragraph"})
        report = evaluate_examples(examples, predictor, minimum_per_role=2)
        self.assertEqual(report["examples_evaluated"], 4)
        self.assertEqual(report["accuracy"], 0.75)
        self.assertAlmostEqual(report["macro_f1"], 0.7333, places=3)
        self.assertTrue(report["evaluation_ready"])
        self.assertNotIn("private", str(report))
        self.assertEqual(report["confusion_matrix"]["title"]["paragraph"], 1)

    def test_excludes_synthetic_and_flags_small_classes(self):
        examples = [
            {"role": "title", "features": ["a"], "synthetic": True},
            {"role": "title", "features": ["b"]},
            {"role": "paragraph", "features": ["c"]},
        ]
        report = evaluate_examples(
            examples, FakePredictor({("b",): "title", ("c",): "paragraph"}),
            minimum_per_role=2,
        )
        self.assertEqual(report["examples_evaluated"], 2)
        self.assertEqual(report["skipped"]["synthetic_excluded"], 1)
        self.assertFalse(report["evaluation_ready"])
        self.assertIn("paragraph", report["under_sampled_roles"])

    def test_invalid_records_are_skipped(self):
        report = evaluate_examples(
            [None, {"role": "not-a-role", "features": ["x"]}],
            FakePredictor({}),
        )
        self.assertEqual(report["examples_evaluated"], 0)
        self.assertEqual(report["skipped"]["invalid_record"], 1)
        self.assertEqual(report["skipped"]["invalid_label_or_features"], 1)
        self.assertFalse(report["evaluation_ready"])


if __name__ == "__main__":
    unittest.main()
