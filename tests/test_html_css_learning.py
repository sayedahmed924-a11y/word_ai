import tempfile
import unittest
from pathlib import Path

from style_learning import (
    _HTMLStyleParser,
    _effective_element_styles,
    _parse_css_rules,
    _selector_matches,
    _html_sample,
)


class HtmlCssLearningTests(unittest.TestCase):
    def test_parser_counts_cells_without_syntax_error(self):
        parser = _HTMLStyleParser()
        parser.feed("<table><tr><th>A</th><td>B</td></tr></table>")
        parser.close()
        self.assertEqual(parser.table_cell_count, 2)
        self.assertEqual(parser.table_shapes, ["1x2"])

    def test_nested_media_and_selector_lists_are_parsed(self):
        rules = _parse_css_rules(
            "h1, .title { color: #123456; } "
            "@media print { table th { background-color: #ddeeff; } }"
        )
        self.assertEqual(len(rules), 3)
        self.assertEqual(rules[0][0], "h1")
        self.assertEqual(rules[1][0], ".title")
        self.assertEqual(rules[2][0], "table th")

    def test_styles_are_resolved_against_elements_and_inline_wins(self):
        elements = [
            ("h1", "title", "main-title", {"color": "#ff0000"}),
            ("p", "intro", "", {}),
            ("td", "important", "", {}),
        ]
        rules = _parse_css_rules(
            "h1, .title { color: #123456; font-size: 22px; } "
            ".intro { color: #222222; } "
            "td.important { background-color: #eeeeee; }"
        )
        resolved = _effective_element_styles(elements, rules)
        self.assertEqual(resolved[0][2]["color"], "#ff0000")
        self.assertEqual(resolved[0][2]["font-size"], "22px")
        self.assertEqual(resolved[1][2]["color"], "#222222")
        self.assertEqual(resolved[2][2]["background-color"], "#eeeeee")

    def test_html_sample_reads_linked_local_css_without_network(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "styles.css").write_text(
                "body { font-family: Tahoma; color: #222222; } "
                "h1 { color: #123456; font-size: 24px; } "
                "table th { background-color: #ddeeff; }",
                encoding="utf-8",
            )
            (root / "sample.html").write_text(
                '<link rel="stylesheet" href="styles.css">'
                '<h1>عنوان</h1><p>متن تجريبي</p>'
                '<table><tr><th>رأس</th></tr></table>',
                encoding="utf-8",
            )
            sample = _html_sample(root / "sample.html")
            self.assertEqual(sample["font_name"], "Tahoma")
            self.assertEqual(sample["title_size"], 18.0)
            self.assertEqual(sample["accent"], [18, 52, 86])
            self.assertEqual(sample["table_fill"], "DDEEFF")
            self.assertGreater(sample["css_rules_applied"], 0)


if __name__ == "__main__":
    unittest.main()
