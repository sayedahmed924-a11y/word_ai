import unittest
from arabic_word_sense import analyze_word_senses, disambiguate_word, find_ambiguous_words

class ArabicWordSenseTests(unittest.TestCase):
    def test_eye_sense_from_visual_context(self):
        r=disambiguate_word("العين","أصابت العين مشكلة في الإبصار والرؤية.")
        self.assertEqual(r["status"],"resolved")
        self.assertEqual(r["selected_sense"]["id"],"human_eye")
    def test_spring_sense_from_water_context(self):
        r=disambiguate_word("عين","تدفقت مياه النبع من عين في الصحراء.")
        self.assertEqual(r["selected_sense"]["id"],"water_spring")
    def test_financial_and_river_bank(self):
        a=disambiguate_word("بنك","فتح العميل حسابا وأودع الأموال في البنك.")
        b=disambiguate_word("بنك","جلسنا على ضفة النهر قرب البنك.")
        self.assertEqual(a["selected_sense"]["id"],"financial_bank")
        self.assertEqual(b["selected_sense"]["id"],"river_bank")
    def test_abstains_when_context_is_insufficient(self):
        r=disambiguate_word("عين","رأيت عين.")
        self.assertEqual(r["status"],"ambiguous")
        self.assertIsNone(r["selected_sense"])
    def test_detects_known_polysemous_words(self):
        self.assertEqual(find_ambiguous_words("قلب الإنسان وعين الماء"),["قلب","عين"])
    def test_article_context_preserves_text(self):
        source="فتح الطالب حسابا في البنك لإيداع المصروفات."
        r=analyze_word_senses(source)
        self.assertEqual(r["results"][0]["selected_sense"]["id"],"financial_bank")
        self.assertFalse(r["integrity"]["text_rewritten"])
    def test_unknown_word_is_not_guessed(self):
        self.assertEqual(disambiguate_word("كلمة","هذا نص عربي.")["status"],"not_in_inventory")

if __name__=="__main__": unittest.main()
