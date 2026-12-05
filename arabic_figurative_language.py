"""Conservative Arabic figurative-language signals.

Detects explicit simile markers and a small set of common metaphor/idiom patterns.
Results are candidates with evidence, never definitive semantic judgments.
Source text is preserved verbatim.
"""
from __future__ import annotations

import re
from typing import Iterable

_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_TRANSLATE = str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي"})

def normalize_arabic(text: str) -> str:
    value = _DIACRITICS.sub("", str(text or "").casefold()).translate(_TRANSLATE)
    return re.sub(r"\s+", " ", value).strip()

def split_sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!؟؛])\s+|\n+", str(text or "")) if x.strip()]

# Explicit comparison constructions: the marker itself is observable evidence.
_SIMILE_PATTERNS = (
    (re.compile(r"\bكان(?:ه|ها|هم|هن|ني|نا)?\b"), "كأن"),
    (re.compile(r"\bكانما\b"), "كأنما"),
    (re.compile(r"\bكما لو\b"), "كما لو"),
    (re.compile(r"\b(?:يشبه|تشبه|يشبهه|تشبهها)\b"), "يشبه"),
    (re.compile(r"\b(?:مثل|كمثل)\b"), "مثل"),
    (re.compile(r"\bك(?:الاسد|القمر|النمر|البحر|الجبل|الذهب|النار|السهم|الصقر)\b"), "الكاف التشبيهية"),
)

# Common Arabic idioms; phrase matches are stronger than isolated keywords.
_IDIOMS = (
    "مد يد العون", "على قدم وساق", "غض الطرف", "وضع النقاط على الحروف",
    "بلغ السيل الزبى", "قلب الصفحة", "كسر حاجز الصمت", "فتح شهية",
    "طوى صفحة الماضي", "ألقى الضوء على"
)

# Conventional metaphorical patterns. These remain candidates because context
# can make some phrases literal (e.g. بحر حقيقي أو باب مفتوح).
_METAPHOR_PATTERNS = (
    (re.compile(r"\b(?:بحر|نهر|سيل|فيض)\s+(?:من\s+)?(?:العلم|المعرفة|الكرم|المشاعر|الأفكار|الدموع)"), "صورة قائمة على الامتداد أو الكثرة"),
    (re.compile(r"\b(?:قلبه|قلبها|قلوبهم)\s+(?:حجر|صخر|ذهب)"), "إسناد صفة مادية للقلب"),
    (re.compile(r"\b(?:ابتسم|يبتسم|ابتسمت)\s+(?:الصباح|الفجر|الدنيا|السماء)"), "إسناد فعل إنساني لغير الإنسان"),
    (re.compile(r"\b(?:بكى|تبكي|بكت)\s+(?:الليل|السماء|الأرض)"), "إسناد فعل إنساني لغير الإنسان"),
    (re.compile(r"\b(?:انفجر|ينفجر|انفجرت)\s+(?:غضبا|ضحكا|بكاء)"), "تعبير تصويري عن شدة الانفعال"),
    (re.compile(r"\b(?:غرق|يغرق|غرقت)\s+في\s+(?:التفكير|الحزن|الهموم|الذكريات|التفاصيل)"), "تصوير الاستغراق بصورة الغرق"),
    (re.compile(r"\b(?:أضاء|ينير|أنار)\s+(?:عقله|فكره|طريقه|دربه)"), "تصوير الفهم أو الهداية بالإضاءة"),
    (re.compile(r"\b(?:مد|يمد|نسج|يبني)\s+(?:جسورا|جسور)"), "صورة مجازية للعلاقات أو التواصل"),
)

def _sentence_signals(sentence: str) -> list[dict]:
    normalized = normalize_arabic(sentence)
    # Keep hamza here: كأن (simile) must not collapse into كان (past-tense verb).
    surface = re.sub(r"\\s+", " ", _DIACRITICS.sub("", str(sentence or "").casefold())).strip()
    signals = []
    for pattern, marker in _SIMILE_PATTERNS:
        match = pattern.search(surface)
        if match:
            signals.append({
                "type":"simile_candidate", "label":"تشبيه محتمل",
                "marker":marker, "matched_text":match.group(0),
                "confidence":"متوسطة" if marker in {"كأن","كأنما","كما لو","يشبه"} else "منخفضة",
                "evidence":"وجود أداة مقارنة صريحة؛ يلزم تحديد طرفي التشبيه من السياق."
            })
            break
    for phrase in _IDIOMS:
        p = normalize_arabic(phrase)
        if p in normalized:
            signals.append({
                "type":"idiom_candidate", "label":"تعبير اصطلاحي محتمل",
                "marker":phrase, "matched_text":phrase, "confidence":"متوسطة",
                "evidence":"مطابقة لعبارة اصطلاحية شائعة؛ قد يختلف معناها بحسب السياق."
            })
            break
    for pattern, explanation in _METAPHOR_PATTERNS:
        match = pattern.search(normalized)
        if match:
            signals.append({
                "type":"metaphor_candidate", "label":"استعارة أو صورة مجازية محتملة",
                "marker":explanation, "matched_text":match.group(0),
                "confidence":"منخفضة",
                "evidence":"مطابقة لنمط تصويري معروف؛ يجب استبعاد المعنى الحرفي قبل اعتماد الحكم."
            })
            break
    return signals

def analyze_arabic_figurative_language(paragraphs: Iterable[str]) -> dict:
    texts = [str(p or "") for p in paragraphs]
    results = []
    counts = {"simile_candidate":0,"metaphor_candidate":0,"idiom_candidate":0}
    for p_index, paragraph in enumerate(texts):
        for s_index, sentence in enumerate(split_sentences(paragraph)):
            signals = _sentence_signals(sentence)
            if not signals:
                continue
            for signal in signals:
                counts[signal["type"]] += 1
            results.append({
                "paragraph_index":p_index, "sentence_index":s_index,
                "text":sentence, "signals":signals,
                "review_required":True
            })
    return {
        "analyzer":"arabic_figurative_language_v1",
        "status":"ready" if texts else "empty",
        "candidate_count":len(results), "counts":counts, "results":results,
        "method":"مطابقة أدوات التشبيه وبعض الأنماط الاستعارية والتعبيرات الاصطلاحية المعروفة.",
        "limitations":[
            "لا يكتشف كل صور البلاغة ولا يفهم المجاز المستحدث تلقائيًا.",
            "وجود كلمة مثل أو كأن لا يثبت وحده اكتمال التشبيه أو صحته البلاغية.",
            "قد تكون العبارة حرفية؛ لذلك تعرض النتائج كمرشحات للمراجعة لا كأحكام نهائية."
        ],
        "integrity":{"source_text_modified":False,"text_rewritten":False}
    }
