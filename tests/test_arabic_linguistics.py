import unittest
from arabic_linguistics import analyze_arabic_sentence, normalize_arabic

class ArabicLinguisticAnalysisTests(unittest.TestCase):
    def test_normalization_removes_diacritics_and_unifies_letters(self):
        self.assertEqual(normalize_arabic("إِدارةُ الطُّلّاب"), "اداره الطلاب")

    def test_detects_definition(self):
        result = analyze_arabic_sentence("يقصد باللائحة مجموعة القواعد المنظمة للدراسة.")
        self.assertEqual(result["sentence_type"], "definition")
        self.assertTrue(any(x["function"] == "definition" for x in result["discourse_functions"]))

    def test_detects_cause_and_effect(self):
        cause = analyze_arabic_sentence("تأخر الطالب بسبب عدم استكمال المستندات.")
        effect = analyze_arabic_sentence("وبالتالي يتم تأجيل اعتماد الطلب.")
        self.assertTrue(any(x["function"] == "cause" for x in cause["discourse_functions"]))
        self.assertTrue(any(x["function"] == "effect" for x in effect["discourse_functions"]))

    def test_detects_instruction_and_prohibition(self):
        instruction = analyze_arabic_sentence("يرجى تقديم الطلب إلى إدارة شئون الطلاب.")
        prohibition = analyze_arabic_sentence("لا يجوز اعتماد الطلب دون مراجعة المستندات.")
        self.assertEqual(instruction["sentence_type"], "instruction")
        self.assertEqual(prohibition["sentence_type"], "prohibition")

    def test_detects_contrast_and_condition(self):
        contrast = analyze_arabic_sentence("لكن يجوز قبول العذر في الحالات الاستثنائية.")
        condition = analyze_arabic_sentence("إذا استوفى الطالب الشروط يتم قبول الطلب.")
        self.assertTrue(any(x["function"] == "contrast" for x in contrast["discourse_functions"]))
        self.assertTrue(any(x["function"] == "condition" for x in condition["discourse_functions"]))

    def test_returns_explainable_grammar_signals(self):
        result = analyze_arabic_sentence("هل تم اعتماد نتيجة الطالب؟")
        self.assertEqual(result["sentence_type"], "question")
        self.assertTrue(result["grammar_signals"]["has_sentence_punctuation"])
        self.assertGreater(result["grammar_signals"]["word_count"], 0)

if __name__ == "__main__":
    unittest.main()
