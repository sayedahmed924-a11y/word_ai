"""Lightweight, explainable Arabic sentence syntax and morphology cues.

This module produces candidate analyses only. It is not a full parser,
diacritizer, or grammatical inflector. It never edits source text.
"""
from __future__ import annotations
import re
from collections import Counter

DIACRITICS = re.compile(r"[\\u064b-\\u065f\\u0670\\u0640]")
TOKEN = re.compile(r"[\\u0600-\\u06ff]+|[0-9٠-٩]+")
VERB_PREFIXES = ("ي", "ت", "أ", "ن")
NOMINAL_PARTICLES = {"إن", "أن", "لكن", "ليت", "لعل", "كأن"}
PREPOSITIONS = {"من", "إلى", "عن", "على", "في", "ب", "ل", "ك", "حتى", "منذ"}
NEGATION = {"لا", "لم", "لن", "ليس", "ليست", "ما"}
PRONOUNS = {"أنا", "نحن", "أنت", "أنتم", "هو", "هي", "هما", "هم", "هن"}
COMMON_VERBS = {"كان", "كانت", "يكون", "تكون", "أصبح", "أصبحت", "صار", "صارت",
 "ذهب", "ذهبوا", "يذهب", "تذهب", "قال", "قالت", "يقول", "تقول", "قدم", "قدموا",
 "يقدم", "تقدم", "تم", "يتم", "تتم", "يجب", "يجوز", "يحق", "يسمح", "يمنع",
 "يحدث", "حدث", "أدى", "تؤدي", "يرتبط", "تتعلق", "يعد", "تعد"}

def normalize(value):
    value = DIACRITICS.sub("", str(value or ""))
    return value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي"}))

def _is_verb_candidate(token):
    word = normalize(token)
    if word in COMMON_VERBS:
        return True
    if len(word) >= 4 and word[0] in VERB_PREFIXES and word[1] in "بتثجحخدذرزسشصضطظعغفقكلمنهوي":
        return word.endswith(("","ون","ين","ان","ت","وا"))
    return False

def analyze_sentence_syntax(sentence):
    raw = str(sentence or "").strip()
    tokens = TOKEN.findall(raw)
    normalized = [normalize(x) for x in tokens]
    if not tokens:
        return {"sentence_type":"empty","clause_type":"unknown","confidence":0.0,
                "tokens":[],"signals":[],"integrity":{"source_text_modified":False}}
    first = normalized[0]
    signals=[]
    if raw.endswith(("؟","?")) or first in {"هل","كيف","لماذا","متى","أين","اين","كم","ماذا"}:
        sentence_type="question"; signals.append("question_marker")
    elif first in NEGATION or any(x in normalized[:3] for x in ("لا يجوز","لم يتم","لن يتم")):
        sentence_type="negative_or_prohibitive"; signals.append("negation_marker")
    elif first in {"يرجى","يرجي","الرجاء"}:
        sentence_type="request"; signals.append("request_marker")
    elif first in {"إن","أن","إذا","اذا","لو","لولا","كلما"}:
        sentence_type="dependent_clause"; signals.append("subordinator")
    else:
        sentence_type="statement"
    first_is_verb = _is_verb_candidate(first)
    has_particle = first in NOMINAL_PARTICLES
    if first_is_verb:
        clause_type="verbal_candidate"; signals.append("verb_like_initial")
    elif has_particle:
        clause_type="nominal_with_particle"; signals.append("nominal_particle")
    elif first in PREPOSITIONS:
        clause_type="prepositional_or_fragment"; signals.append("preposition_initial")
    elif first in PRONOUNS or (first and first[0] in "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"):
        clause_type="nominal_candidate"
    else:
        clause_type="undetermined"
    verb_candidates=[{"token":tokens[i],"index":i} for i,x in enumerate(normalized) if _is_verb_candidate(x)]
    particle_candidates=[{"token":tokens[i],"index":i,"type":"preposition" if x in PREPOSITIONS else "negation" if x in NEGATION else "nominal_particle"}
      for i,x in enumerate(normalized) if x in PREPOSITIONS|NEGATION|NOMINAL_PARTICLES]
    subject_candidate=None
    if clause_type=="verbal_candidate" and len(tokens)>1:
        subject_candidate={"token":tokens[1],"index":1,"role":"possible_subject_or_complement","confidence":"low"}
    elif clause_type=="nominal_candidate" and len(tokens)>1:
        subject_candidate={"token":tokens[0],"index":0,"role":"possible_topic_or_subject","confidence":"low"}
    morphology=[]
    for i,token in enumerate(normalized):
        if token in COMMON_VERBS:
            morphology.append({"token":tokens[i],"candidate":"verb","evidence":"common_verb_lexicon"})
        elif len(token)>=4 and token.endswith(("ون","ين","ات")):
            morphology.append({"token":tokens[i],"candidate":"plural_noun_or_verb_form","evidence":"surface_suffix"})
        elif token.endswith("ة") and len(token)>2:
            morphology.append({"token":tokens[i],"candidate":"feminine_noun_or_adjective","evidence":"taa_marbuta"})
        elif token.startswith("ال") and len(token)>3:
            morphology.append({"token":tokens[i],"candidate":"definite_noun_or_adjective","evidence":"definite_article"})
    confidence=0.72 if clause_type in {"verbal_candidate","nominal_with_particle","prepositional_or_fragment"} else 0.48
    return {"sentence_type":sentence_type,"clause_type":clause_type,"confidence":confidence,
      "signals":signals,"verb_candidates":verb_candidates,"particle_candidates":particle_candidates,
      "subject_candidate":subject_candidate,"morphology_candidates":morphology,
      "token_count":len(tokens),"tokens":tokens,
      "limitations":["تحليل المرشحات سطحي ولا يحسم الإعراب أو الجذر أو الوزن الصرفي.",
       "قد تتشابه صيغ الأفعال والأسماء؛ راجع النتائج قبل استخدامها في قرار حساس."],
      "integrity":{"source_text_modified":False,"text_rewritten":False}}

def analyze_discourse_flow(sentences):
    rows=[]; previous_terms=set()
    for index,sentence in enumerate(sentences):
        tokens=[normalize(x) for x in TOKEN.findall(str(sentence or ""))]
        terms={x for x in tokens if len(x)>3 and x not in {"الذي","التي","هذا","هذه","ذلك","هناك","حيث","على","من","الى","في","كان","كانت","يكون","تكون"}}
        overlap=sorted(terms & previous_terms)
        markers=[]
        normalized=normalize(sentence)
        for marker,kind in (("لذلك","result"),("وبالتالي","result"),("لكن","contrast"),
          ("بالإضافة إلى","addition"),("على الرغم من","concession"),("أولا","sequence"),
          ("ثانيا","sequence"),("أخيرا","sequence"),("مثلا","example"),("لأن","cause")):
            if marker in normalized: markers.append(kind)
        rows.append({"sentence_index":index,"topic_overlap_with_previous":overlap,
          "continuity_score":round(len(overlap)/max(1,len(terms)),3),
          "discourse_transitions":list(dict.fromkeys(markers)),
          "topic_shift_candidate":bool(index and terms and not overlap and len(terms)>=3)})
        previous_terms=terms
    return {"analyzer":"arabic_discourse_flow_v1","sentences":rows,
      "integrity":{"source_text_modified":False,"text_rewritten":False}}
