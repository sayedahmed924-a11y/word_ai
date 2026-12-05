import unittest

from arabic_figurative_language import analyze_arabic_figurative_language


class ArabicFigurativeLanguageTests(unittest.TestCase):
    def test_detects_explicit_simile(self):
        result = analyze_arabic_figurative_language(["الجندي كالأسد في الشجاعة."])
        self.assertEqual(result["candidate_count"], 1)
        signal = result["results"][0]["signals"][0]
        self.assertEqual(signal["type"], "simile_candidate")
        self.assertTrue(result["integrity"]["source_text_modified"] is False)

    def test_does_not_confuse_kan_verb_with_simile(self):
        result = analyze_arabic_figurative_language(["كان الطالب مجتهدا في دراسته."])
        self.assertEqual(result["candidate_count"], 0)

    def test_detects_kaanna_simile_marker(self):
        result = analyze_arabic_figurative_language(["كأنه قمر في جماله."])
        self.assertEqual(result["counts"]["simile_candidate"], 1)

    def test_detects_metaphor_candidate(self):
        result = analyze_arabic_figurative_language(["هو بحر من العلم والمعرفة."])
        self.assertEqual(result["counts"]["metaphor_candidate"], 1)
        self.assertTrue(result["results"][0]["review_required"])

    def test_detects_idiom_candidate(self):
        result = analyze_arabic_figurative_language(["مد يد العون للموظفين."])
        self.assertEqual(result["counts"]["idiom_candidate"], 1)

    def test_does_not_label_plain_sentence(self):
        result = analyze_arabic_figurative_language(["ذهب الطالب إلى الجامعة صباحا."])
        self.assertEqual(result["candidate_count"], 0)

    def test_preserves_original_sentence(self):
        original = "قلبه حجر، لكنه ساعد المحتاج."
        result = analyze_arabic_figurative_language([original])
        self.assertEqual(result["results"][0]["text"], original)
        self.assertFalse(result["integrity"]["text_rewritten"])


if __name__ == "__main__":
    unittest.main()
