import tempfile
import unittest
from pathlib import Path

from docx import Document
from article_intelligence import analyze_article_paragraphs, analyze_docx


class ContextualModelIntegrationTests(unittest.TestCase):
    def test_article_analysis_reports_optional_contextual_model(self):
        from article_intelligence import analyze_article_paragraphs
        result = analyze_article_paragraphs([
            "عنوان المقال",
            "تتناول هذه الفقرة موضوع التعليم والتطوير.",
            "وتوضح الفقرة التالية بعض النتائج والتوصيات.",
        ])
        self.assertIn("contextual_model_analysis", result)
        self.assertIn("idea_analysis", result)
        self.assertIn(result["idea_analysis"]["status"], {"ready", "empty"})
        self.assertIn(result["contextual_model_analysis"]["status"],
                      {"model_not_installed", "ready", "unavailable", "insufficient_text"})

class ArabicArticleIntelligenceTests(unittest.TestCase):
    def test_detects_article_title_and_sections(self):
        result = analyze_article_paragraphs([
            "أهمية القراءة في بناء المجتمع",
            "كيف تسهم القراءة في تطوير الإنسان؟",
            "تعد القراءة من أهم الوسائل التي تساعد الإنسان على اكتساب المعرفة وتوسيع مداركه.",
            "أولاً: تنمية التفكير",
            "• تساعد القراءة على تنمية التفكير النقدي.",
            "وفي الختام، يتضح أن القراءة أساس مهم لتقدم المجتمعات."
        ])
        roles = [item["role"] for item in result["paragraphs"]]
        self.assertEqual(roles[0], "title")
        self.assertEqual(roles[1], "subheading")
        self.assertIn("list_item", roles)
        self.assertIn("conclusion", roles)
        self.assertFalse(result["integrity"]["text_rewritten"])

    def test_preserves_exact_source_text(self):
        paragraphs = ["عنوان المقال", "هذه فقرة عربية بها أرقام 12345 ورموز % وEnglish."]
        result = analyze_article_paragraphs(paragraphs)
        self.assertEqual([p["text"] for p in result["paragraphs"]], paragraphs)
        self.assertEqual(result["integrity"], {"source_text_modified":False, "text_rewritten":False})

    def test_detects_caption_and_reference(self):
        result = analyze_article_paragraphs(["مقال تجريبي", "جدول رقم ٢: مقارنة النتائج", "المراجع", "https://example.com"])
        roles = [item["role"] for item in result["paragraphs"]]
        self.assertIn("caption", roles)
        self.assertIn("section_heading", roles)
        self.assertIn("reference", roles)

    def test_long_paragraph_warning(self):
        result = analyze_article_paragraphs(["عنوان المقال", "هذه جملة طويلة. " * 100])
        self.assertTrue(result["quality"]["long_paragraph_indices"])


    def test_integrates_context_and_word_sense_analysis(self):
        result = analyze_article_paragraphs([
            "أهمية القراءة",
            "فتح العميل حسابا وأودع الأموال في البنك.",
            "ولذلك ارتفعت السيولة في المؤسسة."
        ])
        self.assertIn("context_analysis", result)
        self.assertIn("word_sense_analysis", result)
        self.assertIn("reference_analysis", result)
        self.assertEqual(result["reference_analysis"]["analyzer"], "arabic_reference_resolution_v1")
        bank = next(x for x in result["word_sense_analysis"]["results"] if x["normalized_word"] == "بنك")
        self.assertEqual(bank["selected_sense"]["id"], "financial_bank")
        self.assertEqual(result["integrity"], {"source_text_modified":False, "text_rewritten":False})

    def test_analyzes_docx_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "article.docx"
            doc = Document()
            doc.add_paragraph("عنوان المقال")
            doc.add_paragraph("هذه فقرة عربية توضيحية مكتملة.")
            doc.add_table(rows=1, cols=1).cell(0, 0).text = "جدول"
            doc.save(path)
            result = analyze_docx(path)
            self.assertEqual(result["source"]["table_count"], 1)
            self.assertEqual(result["paragraph_count"], 2)

    def test_integrates_syntax_and_discourse_flow(self):
        result = analyze_article_paragraphs([
            "الطالب يقدم الطلب.",
            "لذلك يتم فحص الطلب.",
            "لكن القرار يحتاج مراجعة."
        ])
        self.assertEqual(len(result["syntax_analysis"]), 3)
        self.assertIn("clause_type", result["syntax_analysis"][0])
        self.assertEqual(result["discourse_flow"]["analyzer"], "arabic_discourse_flow_v1")
        self.assertIn("result", result["discourse_flow"]["sentences"][1]["discourse_transitions"])
        self.assertFalse(result["syntax_analysis"][0]["integrity"]["text_rewritten"])

    def test_syntax_analyzer_abstains_on_empty_and_detects_question(self):
        from arabic_syntax_analysis import analyze_sentence_syntax
        self.assertEqual(analyze_sentence_syntax("")["clause_type"], "unknown")
        self.assertEqual(analyze_sentence_syntax("هل تم اعتماد الطلب؟")["sentence_type"], "question")

    def test_semantic_map_connects_discourse_and_repeated_topics(self):
        result = analyze_article_paragraphs([
            "التعليم أساس تقدم المجتمع.",
            "يساعد التعليم على بناء المجتمع وتطوير المهارات.",
            "لذلك يزداد تقدم المجتمع."
        ])
        semantic = result["semantic_map"]
        self.assertEqual(semantic["analyzer"], "arabic_semantic_map_v1")
        self.assertTrue(semantic["nodes"])
        self.assertTrue(semantic["concept_candidates"])
        self.assertFalse(semantic["integrity"]["text_rewritten"])

    def test_table_analysis_preserves_cells_and_detects_shape(self):
        from arabic_semantic_map import analyze_tables
        rows = [["الاسم", "الدرجة"], ["أحمد", "90"], ["سارة", "95"]]
        result = analyze_tables([rows])
        table = result["tables"][0]
        self.assertEqual(table["row_count"], 3)
        self.assertEqual(table["column_count"], 2)
        self.assertTrue(table["header_candidate"])
        self.assertEqual(table["rows"], rows)

    def test_docx_analysis_includes_actual_table_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.docx"
            doc = Document()
            doc.add_paragraph("تحليل النتائج")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0,0).text = "الاسم"
            table.cell(0,1).text = "الدرجة"
            table.cell(1,0).text = "أحمد"
            table.cell(1,1).text = "90"
            doc.save(path)
            result = analyze_docx(path)
            self.assertEqual(result["semantic_map"]["table_analysis"]["table_count"], 1)
            self.assertEqual(result["semantic_map"]["table_analysis"]["tables"][0]["rows"][1][1], "90")

    def test_semantic_map_finds_repeated_arabic_concepts(self):
        from arabic_semantic_map import build_semantic_map
        result = build_semantic_map([
            "التعليم أساس تقدم المجتمع.",
            "يساعد التعليم على بناء المجتمع.",
        ])
        labels = [item["label"] for item in result["concept_candidates"]]
        self.assertIn("التعليم", labels)
        self.assertIn("المجتمع", labels)

    def test_semantic_formatting_recommends_definition_obligation_and_result(self):
        from formatting_decisions import build_formatting_plan
        paragraphs = [
            {"index":0,"text":"يقصد بالتعليم اكتساب المعرفة.","role":"body","confidence":0.91,"style":{}},
            {"index":1,"text":"يجب على الطالب تقديم الطلب.","role":"body","confidence":0.91,"style":{}},
            {"index":2,"text":"لذلك تتحسن النتائج.","role":"body","confidence":0.91,"style":{}},
        ]
        content = {"sentences":[
            {"paragraph_index":0,"functions":[{"type":"definition"}],"intent_evidence":[]},
            {"paragraph_index":1,"functions":[],"intent_evidence":[{"type":"obligation"}]},
            {"paragraph_index":2,"functions":[{"type":"result"}],"intent_evidence":[]},
        ]}
        plan = build_formatting_plan({"paragraphs":paragraphs},content_understanding=content)
        roles = [item["semantic_role"] for item in plan["semantic_decisions"]]
        self.assertEqual(roles, ["definition","obligation","result"])
        self.assertTrue(all(item["source_text_preserved"] for item in plan["semantic_decisions"]))
        self.assertTrue(plan["policy"]["semantic_styles_are_proposals_only"])

    def test_semantic_formatting_does_not_override_low_confidence(self):
        from formatting_decisions import build_formatting_plan
        plan = build_formatting_plan(
            {"paragraphs":[{"index":0,"text":"يجب الحضور.","role":"paragraph","confidence":0.4}]},
            content_understanding={"sentences":[{"paragraph_index":0,"functions":[],"intent_evidence":[{"type":"obligation"}]}]}
        )
        self.assertEqual(plan["semantic_decisions"], [])
        self.assertEqual(plan["decisions"][0]["decision"], "manual_review")

    def test_table_formatting_is_suggested_without_restructuring(self):
        from formatting_decisions import build_formatting_plan
        plan = build_formatting_plan({"paragraphs":[]},table_analysis={"tables":[
            {"table_index":0,"header_candidate":True,"row_count":2,"column_count":2,"header_candidate_values":["الاسم","الدرجة"]}
        ]})
        self.assertEqual(plan["table_decisions"][0]["decision"], "apply_table_header_style")
        self.assertTrue(plan["policy"]["tables_are_never_restructured_automatically"])

    def test_document_structure_groups_sections_and_flags_uncertainty(self):
        result = analyze_article_paragraphs([
            "أثر التكنولوجيا في التعليم", "مقدمة",
            "تتناول هذه الدراسة أثر التكنولوجيا في العملية التعليمية.", "الأدلة",
            "تشير البيانات إلى تحسن مستوى التفاعل لدى الطلاب.", "النتائج",
            "توصلت الدراسة إلى تحسن المشاركة.", "التوصيات",
            "ينبغي تدريب المعلمين على الأدوات الرقمية.", "الخاتمة",
            "وفي الختام، تؤكد النتائج أهمية الاستخدام الواعي."
        ])
        structure = result["document_structure"]
        self.assertEqual(structure["analyzer"], "arabic_document_structure_v1")
        roles = [item["section_role"] for item in structure["paragraph_roles"]]
        for expected in ("introduction","evidence","results","recommendations","conclusion"):
            self.assertIn(expected, roles)
        self.assertTrue(structure["sections"])
        self.assertFalse(structure["integrity"]["text_rewritten"])

    def test_document_structure_does_not_invent_missing_sections(self):
        from document_structure import analyze_document_structure
        structure = analyze_document_structure([
            {"index":0,"text":"عنوان","role":"title"},
            {"index":1,"text":"فقرة شرح طويلة توضح موضوع المستند.","role":"body"},
        ])
        self.assertNotIn("conclusion", [item["role"] for item in structure["sections"]])
        self.assertTrue(structure["sequence_warnings"])
        self.assertTrue(all(item["requires_review"] for item in structure["paragraph_roles"] if item["section_role"]=="development"))
