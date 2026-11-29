import unittest

from tiny_format_ai import train_tiny_format_ai, predict_tiny_format_ai


class TinyFormatAITests(unittest.TestCase):
    def test_trains_tiny_network_and_predicts_bounded_style(self):
        samples = []
        for i in range(6):
            samples.append({
                "structure": {
                    "paragraph_count": 8 + i * 5, "table_count": i % 3,
                    "list_count": i, "heading_count": 1 + i,
                    "average_paragraph_length": 40 + i * 8,
                    "text_length": 500 + i * 120,
                    "table_cell_count": i * 4, "image_count": i % 2,
                },
                "font_size": 10 + i * 0.3, "title_size": 17 + i * 0.4,
                "heading_size": 13 + i * 0.2, "space_after": 5 + i * 0.2,
                "line_spacing": 1.1 + i * 0.02, "margin": 1.8 + i * 0.05,
                "table_font_size": 9 + i * 0.2,
            })
        trained = train_tiny_format_ai(samples, epochs=30)
        self.assertTrue(trained["available"])
        self.assertEqual(trained["algorithm"], "tiny_mlp_8_6_7")
        prediction = predict_tiny_format_ai(trained["model"], samples[0]["structure"])
        self.assertTrue(8 <= prediction["font_size"] <= 24)
        self.assertTrue(12 <= prediction["title_size"] <= 36)
        self.assertTrue(1 <= prediction["margin"] <= 3.5)

    def test_requires_four_training_samples(self):
        result = train_tiny_format_ai([{"structure": {}}] * 3)
        self.assertFalse(result["available"])
        self.assertIsNone(result["model"])


if __name__ == "__main__":
    unittest.main()
