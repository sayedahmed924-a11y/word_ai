"""Conservative Arabic word-sense disambiguation for offline use.

Uses a small, editable sense inventory and contextual evidence cues.
It abstains when evidence is weak or competing senses are close. This is not
a substitute for a pretrained contextual language model.
"""
from __future__ import annotations
import re
from typing import Iterable

_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_WORD_RE = re.compile(r"[\u0600-\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_TRANSLATE = str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي"})

def normalize_arabic(text: str) -> str:
    value = _DIACRITICS.sub("", str(text or "").casefold()).translate(_TRANSLATE)
    return re.sub(r"\s+", " ", value).strip()

SENSES = {
 "عين":[
  {"id":"human_eye","gloss":"عضو الإبصار","cues":["ابصار","نظر","رؤية","دموع","شبكية","قرنية","رمش","بصر"]},
  {"id":"water_spring","gloss":"نبع ماء","cues":["نبع","مياه","ماء","بئر","ينبوع","تدفق","جفت","واحة"]},
  {"id":"spy","gloss":"شخص يراقب وينقل المعلومات","cues":["جاسوس","مخابرات","تجسس","يراقب","معلومات سرية","عدو","رصد"]},
  {"id":"specific_person","gloss":"الشخص المقصود بذاته","cues":["اختار","تكليف","تعيين","منصب","شخص بعينه","عينه مديرا"]}],
 "بنك":[
  {"id":"financial_bank","gloss":"مؤسسة مالية","cues":["حساب","مصرف","قرض","إيداع","سحب","فائدة","أموال","تحويل","رصيد"]},
  {"id":"river_bank","gloss":"ضفة نهر","cues":["نهر","ضفة","مجرى","مياه","جلسنا","شاطئ","فيضان"]}],
 "فصل":[
  {"id":"school_term","gloss":"فترة دراسية","cues":["دراسي","طلاب","امتحان","مقرر","الترم","مدرسة","جامعة","درجات"]},
  {"id":"chapter","gloss":"قسم من كتاب أو بحث","cues":["كتاب","بحث","عنوان","مبحث","محتويات","يتناول"]},
  {"id":"separation","gloss":"إبعاد أو إنهاء علاقة أو خدمة","cues":["موظف","خدمة","عمل","قرار","تأديبي","إنهاء","عقوبة"]},
  {"id":"season","gloss":"موسم من السنة","cues":["شتاء","صيف","ربيع","خريف","طقس","حرارة","أمطار"]}],
 "مادة":[
  {"id":"study_subject","gloss":"مقرر دراسي","cues":["دراسية","مقرر","امتحان","طلاب","منهج","محاضرة","نجاح","رسوب"]},
  {"id":"substance","gloss":"مادة أو مركب مادي","cues":["كيميائية","كيمياء","عنصر","تفاعل","كثافة","صلبة","سائلة","غازية"]},
  {"id":"legal_article","gloss":"نص قانوني أو لائحي","cues":["قانون","لائحة","تنص","فقرة","تشريع","عقوبة","البند"]}],
 "علم":[
  {"id":"knowledge","gloss":"المعرفة والدراسة","cues":["معرفة","تعلم","باحث","دراسة","علوم","اكتشاف","ثقافة"]},
  {"id":"flag","gloss":"راية أو شعار","cues":["راية","بلاد","يرفرف","سارية","ألوان","وطن"]},
  {"id":"science","gloss":"منهج علمي أو تخصص","cues":["تجربة","فرضية","بحث","مختبر","فيزياء","منهج","قياس"]}],
 "قلب":[
  {"id":"organ","gloss":"عضو يضخ الدم","cues":["نبض","دم","شريان","وريد","طبيب","عضلة","صدر","قسطرة"]},
  {"id":"center","gloss":"مركز الشيء أو وسطه","cues":["وسط","مركز","مدينة","العاصمة","المنطقة","القرية"]},
  {"id":"emotion","gloss":"العاطفة أو الوجدان","cues":["حب","حزن","فرح","مشاعر","حنين","رحمة","عاطفة"]}],
 "بحر":[
  {"id":"sea","gloss":"مسطح مائي واسع","cues":["مياه","ساحل","موج","سفينة","شاطئ","ملاحة","ملح"]},
  {"id":"poetry_meter","gloss":"وزن شعري","cues":["شعر","عروض","قصيدة","تفعيلة","وزن","قافية","القصيدة"]},
  {"id":"abundance","gloss":"كثرة أو سعة مجازية","cues":["علم","كرم","واسع","غزير","معرفة","عطاء"]}],
 "رأس":[
  {"id":"body_part","gloss":"جزء من جسم الإنسان أو الحيوان","cues":["شعر","عين","ألم","جمجمة","وجه","رقبة","صداع"]},
  {"id":"leader","gloss":"قائد أو مسؤول","cues":["رئيس","مدير","وفد","اجتماع","دولة","قسم","بعثة"]},
  {"id":"top_or_start","gloss":"أعلى الشيء أو بدايته","cues":["جبل","قائمة","صفحة","شارع","قمة","بداية"]}],
 "يد":[
  {"id":"hand","gloss":"عضو من الجسم","cues":["أصابع","كف","ذراع","قبض","لمس","جرح"]},
  {"id":"help","gloss":"المساعدة أو الدعم","cues":["مساعدة","عون","دعم","ساند","تعاون","مد العون"]},
  {"id":"possession_or_control","gloss":"الملكية أو السيطرة","cues":["تحت","سيطرة","ملكية","سلطة","تصرف","في حوزة"]}],
 "لسان":[
  {"id":"tongue_organ","gloss":"عضو النطق والتذوق","cues":["تذوق","فم","كلام","نطق","طبيب","حاسة"]},
  {"id":"language","gloss":"لغة أو نظام تعبير","cues":["عربي","انجليزي","لغة","يتحدث","ترجمة","لهجة","لغات"]},
  {"id":"expression","gloss":"القول أو طريقة التعبير","cues":["شاعر","فصيح","بلاغة","مدح","ذم","لسانه","كلمات"]}]
}

def _canonical_word(word: str) -> str:
    value = normalize_arabic(word).strip(" \t\n.,،؛:!?؟()[]{}«»\"'")
    # Strip a single attached conjunction/preposition only when the remainder
    # is a known inventory entry; this avoids over-normalizing ordinary words.
    if len(value) > 2 and value[0] in "وفبكل" and value[1:] in SENSES:
        value = value[1:]
    if value.startswith("ال") and value[2:] in SENSES:
        return value[2:]
    return value

def disambiguate_word(word: str, context: str, min_score: float = 0.18, min_margin: float = 0.10) -> dict:
    target = _canonical_word(word)
    senses = SENSES.get(target, [])
    normalized_context = normalize_arabic(context)
    if not senses:
        return {"word":word,"status":"not_in_inventory","selected_sense":None,"candidates":[],"confidence":0.0}
    ranked = []
    for sense in senses:
        hits = [cue for cue in sense["cues"] if normalize_arabic(cue) in normalized_context and normalize_arabic(cue) != target]
        score = len(hits) / max(3, min(8, len(sense["cues"])))
        ranked.append({**sense,"score":round(score,4),"evidence":hits})
    ranked.sort(key=lambda item:item["score"], reverse=True)
    best = ranked[0]
    second = ranked[1]["score"] if len(ranked)>1 else 0.0
    margin = best["score"] - second
    selected = best["score"] >= min_score and margin >= min_margin
    return {
      "word":word,"normalized_word":target,"status":"resolved" if selected else "ambiguous",
      "selected_sense":{"id":best["id"],"gloss":best["gloss"]} if selected else None,
      "confidence":round(min(0.95,best["score"]*0.65+margin*0.35),3) if selected else 0.0,
      "reason":"ترجيح مبني على قرائن سياقية ظاهرة" if selected else "الأدلة غير كافية أو متقاربة؛ لم يتم التخمين",
      "candidates":ranked,"integrity":{"context_modified":False}}

def find_ambiguous_words(text: str) -> list[str]:
    tokens = [_canonical_word(token) for token in _WORD_RE.findall(str(text or ""))]
    return list(dict.fromkeys(token for token in tokens if token in SENSES))

def analyze_word_senses(text: str, words: Iterable[str] | None = None) -> dict:
    targets = list(words) if words is not None else find_ambiguous_words(text)
    results = [disambiguate_word(word,text) for word in targets]
    return {"analyzer":"arabic_word_sense_v1","results":results,
      "resolved_count":sum(x["status"]=="resolved" for x in results),
      "ambiguous_count":sum(x["status"]=="ambiguous" for x in results),
      "unknown_count":sum(x["status"]=="not_in_inventory" for x in results),
      "integrity":{"source_text_modified":False,"text_rewritten":False}}
