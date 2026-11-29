import json
import tempfile
import unittest
from pathlib import Path

from docx import Document

from style_recommender import recommend_style_profiles, get_recommended_profile
from feedback_learning import record_format_feedback


def make_doc(path, paragraph_count=4, table_rows=2, table_cols=3):
    doc = Document()
    for i in range(paragraph_count):
        doc.add_paragraph("نص تجريبي " + str(i))
    table = doc.add_table(rows=table_rows, cols=table_cols)
    for row in table.rows:
        for cell in row.cells:
            cell.text = "بيان"
    doc.save(path)


class StyleRecommenderTests(unittest.TestCase):
    def test_empty_library_requires_review(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "doc.docx"
            make_doc(path)
            doc = Document(path)
            result = recommend_style_profiles(doc, {})
            self.assertIsNone(result["selected_profile"])
            self.assertTrue(result["needs_review"])

    def test_nearest_matching_example_is_selected_and_explained(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "doc.docx"
            make_doc(path, paragraph_count=4, table_rows=2, table_cols=3)
            doc = Document(path)
            from style_learning import _document_structure
            structure = _document_structure(doc)
            library = {
                "نمط التقارير": {
                    "samples": [{
                        "source": "report-example.html",
                        "document_type": "تقرير إداري",
                        "structure": structure,
                        "font_name": "Tahoma",
                    }]
                },
                "نمط بعيد": {
                    "samples": [{
                        "source": "data-example.docx",
                        "document_type": "كشف بيانات",
                        "structure": {
                            "paragraph_count": 40, "table_count": 10,
                            "list_count": 0, "heading_count": 15,
                            "average_paragraph_length": 300, "text_length": 10000,
                            "table_cell_count": 300, "table_column_count": 80,
                            "max_table_columns": 20, "section_count": 1,
                            "image_count": 10, "header_text_length": 0,
                            "footer_text_length": 0, "page_break_count": 8,
                            "page_width_cm": 21, "page_height_cm": 29.7,
                            "block_sequence": ["P"] * 40, "table_shapes": ["10x20"],
                        }
                    }]
                }
            }
            result = recommend_style_profiles(doc, library, "تقرير إداري")
            self.assertEqual(result["selected_profile"], "نمط التقارير")
            self.assertGreaterEqual(result["confidence"], 0.55)
            self.assertEqual(result["ranked"][0]["matched_example"], "report-example.html")
            self.assertFalse(result["needs_review"])

    def test_feedback_changes_ranking_only_after_repeated_decisions(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "doc.docx"
            make_doc(path)
            doc = Document(path)
            from style_learning import _document_structure
            structure = _document_structure(doc)
            library = {
                "style-a": {"samples": [{
                    "source": "a.html", "document_type": "تقرير إداري",
                    "structure": structure,
                }]},
                "style-b": {"samples": [{
                    "source": "b.html", "document_type": "تقرير إداري",
                    "structure": structure,
                }]},
            }
            feedback_path = Path(temp) / "feedback.json"
            for _ in range(4):
                record_format_feedback("style-a", False, feedback_path=feedback_path)
                record_format_feedback("style-b", True, feedback_path=feedback_path)
            result = recommend_style_profiles(
                doc, library, "تقرير إداري", feedback_path=feedback_path
            )
            self.assertEqual(result["ranked"][0]["profile_name"], "style-b")
            self.assertGreater(result["ranked"][0]["feedback_adjustment"], 0)
            self.assertLess(
                next(x for x in result["ranked"] if x["profile_name"] == "style-a")["feedback_adjustment"],
                0,
            )

    def test_profile_resolver_returns_learned_visual_style(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "doc.docx"
            make_doc(path)
            doc = Document(path)
            from style_learning import _document_structure
            structure = _document_structure(doc)
            library = {
                "blue-office": {
                    "label": "نمط المكتب الأزرق",
                    "font_size": 12, "title_size": 20, "heading_size": 15,
                    "space_after": 6, "line_spacing": 1.15, "margin": 2.0,
                    "accent": [20, 70, 120], "table_fill": "DDEEFF",
                    "font_name": "Tahoma", "table_font_size": 10,
                    "body_color": [30, 30, 30], "title_color": [20, 70, 120],
                    "heading_color": [20, 70, 120], "table_border": "AABBCC",
                    "samples": [{
                        "source": "blue.html",
                        "document_type": "تقرير إداري",
                        "structure": structure,
                        "font_size": 12, "title_size": 20, "heading_size": 15,
                        "space_after": 6, "line_spacing": 1.15, "margin": 2.0,
                        "accent": [20, 70, 120], "table_fill": "DDEEFF",
                        "font_name": "Tahoma", "table_font_size": 10,
                        "body_color": [30, 30, 30], "title_color": [20, 70, 120],
                        "heading_color": [20, 70, 120], "table_border": "AABBCC",
                    }]
                }
            }
            library_path = Path(temp) / "style_library.json"
            library_path.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")
            recommendation, profile = get_recommended_profile(
                doc, library, "تقرير إداري", library_path=library_path
            )
            self.assertEqual(recommendation["selected_profile"], "blue-office")
            self.assertEqual(profile["font_name"], "Tahoma")
            self.assertEqual(profile["table_fill"], "DDEEFF")


if __name__ == "__main__":
    unittest.main()
