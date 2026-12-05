"""Conservative Arabic main-idea and supporting-idea extraction.

Uses transparent lexical centrality, paragraph position, headings and discourse
signals. It proposes candidates with evidence; it does not paraphrase or rewrite.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

_DIACRITICS = re.compile(r"[\\u064b-\\u065f\\u0670\\u0640]")
_WORD = re.compile(r"[\\u0600-\\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_TRANSLATE = str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي"})
_STOP = {
    "من","في","على","الى","عن","مع","هذا","هذه","ذلك","تلك","التي","الذي",
    "هو","هي","كان","كانت","يكون","تكون","تم","قد","ما","لا","لم","لن",
    "ان","ثم","او","و","ف","ب","ل","إن","أن","كل","بعض","بين","عند","كما",
    "حيث","الى","إلى","بعد","قبل","حتى","اذا","إذا","هناك","هنا","به","لها"
}

def _normalize(text: str) -> str:
    value = _DIACRITICS.sub("", str(text or "").casefold()).translate(_TRANSLATE)
    return re.sub(r"\\s+", " ", value).strip()

def _tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(_normalize(text)) if len(w) > 2 and w not in _STOP]

def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!؟؛])\\s+|\\n+", str(text or "")) if s.strip()]

def analyze_main_and_supporting_ideas(paragraphs: Iterable[str], contextual_analysis: dict | None = None) -> dict:
    texts = [str(p or "").strip() for p in paragraphs]
    nonempty = [(i, p) for i, p in enumerate(texts) if p]
    if not nonempty:
        return {
            "analyzer":"arabic_idea_map_v1", "status":"empty",
            "main_idea":None, "supporting_ideas":[], "integrity":{"source_text_modified":False}
        }

    token_sets = {i:set(_tokens(p)) for i,p in nonempty}
    frequencies = Counter(token for words in token_sets.values() for token in words)
    candidates = []
    for ordinal, (index, paragraph) in enumerate(nonempty):
        words = _tokens(paragraph)
        unique = set(words)
        centrality = sum(frequencies[w] for w in unique) / max(len(unique), 1)
        length_bonus = min(len(words), 35) / 35
        position_bonus = 0.10 if ordinal == 0 else (0.06 if ordinal == 1 else 0.0)
        conclusion_bonus = 0.07 if any(x in _normalize(paragraph) for x in
            ("وفي الختام","خلاصة القول","نستنتج مما سبق","وبناء على ما تقدم")) else 0.0
        heading_bonus = 0.08 if len(words) <= 10 and not re.search(r"[.!؟؛]$", paragraph) else 0.0
        score = centrality + 0.18*length_bonus + position_bonus + conclusion_bonus + heading_bonus
        candidates.append({"paragraph_index":index,"text":paragraph,"score":round(score,4),
                           "keywords":sorted(unique, key=lambda w:(-frequencies[w],w))[:8],
                           "evidence":[]})

    # Prefer a short document title as the topic label, while the main-idea
    # paragraph remains a complete statement whenever one exists.
    main = max(candidates, key=lambda x:x["score"])
    if len(_tokens(main["text"])) < 5:
        complete = [x for x in candidates if len(_tokens(x["text"])) >= 5]
        if complete:
            main = max(complete, key=lambda x:x["score"])

    main_terms = set(_tokens(main["text"]))
    support = []
    for item in candidates:
        if item["paragraph_index"] == main["paragraph_index"]:
            continue
        terms = set(_tokens(item["text"]))
        union = main_terms | terms
        overlap = main_terms & terms
        similarity = len(overlap)/len(union) if union else 0.0
        item["topic_overlap"] = sorted(overlap)[:10]
        item["topic_similarity"] = round(similarity,3)
        item["relation_hint"] = "lexical_support" if similarity >= 0.12 else "unconfirmed"
        item["evidence"] = (["اشتراك في مفردات موضوع الفكرة الرئيسية"] if overlap else
                            ["لا يوجد تداخل لفظي كافٍ؛ قد تكون الفقرة فكرة مستقلة"])
        support.append(item)

    support.sort(key=lambda x:(-x["topic_similarity"], x["paragraph_index"]))
    score_values = [x["topic_similarity"] for x in support]
    average = sum(score_values)/len(score_values) if score_values else 0.0
    confidence = "متوسطة" if average >= 0.16 else "منخفضة"
    model_status = (contextual_analysis or {}).get("status","not_used")
    return {
        "analyzer":"arabic_idea_map_v1", "status":"ready",
        "main_idea":{
            "paragraph_index":main["paragraph_index"], "text":main["text"],
            "keywords":main["keywords"], "score":main["score"],
            "confidence":"إرشادية فقط",
            "evidence":[
                "مركزية مفردات الفقرة مقارنة ببقية فقرات المستند",
                "وزن محدود لموضع الفقرة وطولها وعلامات الخاتمة أو العنوان"
            ]
        },
        "supporting_ideas":support,
        "overall_confidence":confidence,
        "method":"تحليل تكرار المفردات ومركزيتها وموقع الفقرة؛ لا يثبت وحده العلاقة المنطقية.",
        "contextual_model_status":model_status,
        "limitations":[
            "هذه خريطة أفكار أولية قابلة للمراجعة وليست تلخيصًا دلاليًا كاملًا.",
            "قد يختار النظام فقرة محورية خاطئة إذا كان المقال طويلًا أو متعدد الموضوعات.",
            "تشابه الكلمات لا يساوي بالضرورة تشابه المعنى؛ النموذج السياقي الاختياري لا يحسم الفكرة وحده."
        ],
        "integrity":{"source_text_modified":False,"text_rewritten":False}
    }
