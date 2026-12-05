"""Explainable Arabic content understanding for document formatting.

Extracts sentence functions, modality, negation, numeric entities and topic
candidates. Signals are evidence, not definitive linguistic parses. Source
text is never rewritten.
"""
from __future__ import annotations
import re
from collections import Counter

DIACRITICS = re.compile(r"[\\u064b-\\u065f\\u0670\\u0640]")
WORD = re.compile(r"[\\u0600-\\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
SENTENCE_SPLIT = re.compile(r"(?<=[.!؟؛?])\\s+|\\n+")
TRANSLATE = str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي","ؤ":"و","ئ":"ي"})
STOP = {"من","في","على","الى","عن","مع","هذا","هذه","ذلك","تلك","التي","الذي","هو","هي","كان","كانت","يكون","تكون","تم","قد","ما","لا","لم","لن","ان","ثم","او","و","ف","ب","ل","كل","بعض","بين","عند","كما","حيث","بعد","قبل","حتى","اذا","هناك","هنا","به","لها"}
FUNCTIONS = {
 "definition":("يقصد ب","يعرف","تعرف","هو عبارة عن","هي عبارة عن","يعني"),
 "explanation":("بمعنى آخر","بعبارة أخرى","والمقصود","أي أن","حيث إن"),
 "cause":("بسبب","نظرا ل","نتيجة ل","يرجع ذلك إلى","لأن","لان"),
 "result":("لذلك","وبالتالي","ومن ثم","مما أدى إلى","يترتب على ذلك","وعليه"),
 "contrast":("لكن","ولكن","غير أن","على الرغم من","في المقابل","بينما"),
 "condition":("إذا","إن","في حالة","بشرط","ما لم"),
 "purpose":("بهدف","من أجل","لكي","حتى يتم","الغرض من"),
 "example":("مثلا","على سبيل المثال","ومن أمثلة ذلك"),
 "sequence":("أولا","ثانيا","ثالثا","أخيرا","بعد ذلك","لاحقا"),
 "summary":("خلاصة القول","باختصار","ومجمل القول"),
 "conclusion":("وفي الختام","ختاما","نستنتج مما سبق","وبناء على ما تقدم"),
 "addition":("بالإضافة إلى","فضلا عن","كذلك","أيضا","علاوة على ذلك"),
}
INTENT = {
 "instruction":("يرجى","يرجي","يجب","يلزم","يتعين","على الطالب","على السادة","يرجى من"),
 "prohibition":("لا يجوز","يحظر","يمنع","غير مسموح","لا يسمح"),
 "permission":("يجوز","يحق","يسمح","يمكن"),
 "obligation":("يتوجب","يلتزم","ملزم","من الواجب"),
 "question":("هل","ما","ماذا","كيف","متى","أين","اين","لماذا","كم"),
}
MODAL = {
 "certainty":("بالتأكيد","من المؤكد","لا شك أن","بلا شك"),
 "possibility":("قد","ربما","من المحتمل","يمكن أن"),
 "necessity":("يجب","يلزم","يتعين","ضرورة"),
 "recommendation":("يفضل","ينبغي","يوصى","من الأفضل"),
}
DATE = re.compile(r"(?<!\\w)(?:[0-9٠-٩]{1,2}[/.-][0-9٠-٩]{1,2}[/.-][0-9٠-٩]{2,4}|[0-9٠-٩]{4})(?!\\w)")
NUMBER = re.compile(r"[0-9٠-٩]+(?:[,.٫][0-9٠-٩]+)?")
CURRENCY = re.compile(r"(?:جنيه|جنيهًا|جنيهات|دولار|ريال|درهم|د\.ك|EGP|USD)",re.I)

def normalize(text):
 value=DIACRITICS.sub("",str(text or "").casefold()).translate(TRANSLATE)
 return re.sub(r"\\s+"," ",value).strip()

def _hits(text, mapping):
 norm=normalize(text); found=[]
 for label, phrases in mapping.items():
  for phrase in phrases:
   p=normalize(phrase)
   if re.search(r"(?<![\\u0600-\\u06ff])"+re.escape(p)+r"(?![\\u0600-\\u06ff])",norm):
    found.append({"type":label,"marker":phrase}); break
 return found

def _keywords(text):
 tokens=[w for w in WORD.findall(normalize(text)) if len(w)>2 and w not in STOP and not w.isdigit()]
 return [w for w,_ in Counter(tokens).most_common(8)]

def analyze_arabic_content(paragraphs):
 """Build an explainable content map without changing paragraph text."""
 texts=[str(p or "") for p in paragraphs]
 sentence_rows=[]; paragraph_rows=[]; all_numbers=[]; all_dates=[]
 for pi, paragraph in enumerate(texts):
  sentences=[x.strip() for x in SENTENCE_SPLIT.split(paragraph) if x.strip()]
  local=[]
  for si, sentence in enumerate(sentences):
   functions=_hits(sentence,FUNCTIONS)
   intents=_hits(sentence,INTENT)
   modalities=_hits(sentence,MODAL)
   norm=normalize(sentence)
   negation=[]
   for marker in ("لا","لم","لن","ليس","ليست","غير","عدم","دون"):
    if re.search(r"(?<![\\u0600-\\u06ff])"+marker+r"(?![\\u0600-\\u06ff])",norm):
     negation.append(marker)
   dates=DATE.findall(sentence)
   numbers=NUMBER.findall(sentence)
   row={"paragraph_index":pi,"sentence_index":si,"text":sentence,
        "functions":functions,"intent":intents[0]["type"] if intents else "statement",
        "intent_evidence":intents,"modality":modalities,"negation_markers":negation,
        "keywords":_keywords(sentence),"complete_sentence":bool(re.search(r"[.!؟؛?]$",sentence) or len(WORD.findall(sentence))>=7),
        "confidence":"evidence_based"}
   local.append(row); sentence_rows.append(row)
   for value in dates: all_dates.append({"paragraph_index":pi,"value":value})
   for value in numbers: all_numbers.append({"paragraph_index":pi,"value":value,"currency_context":bool(CURRENCY.search(sentence))})
  function_counts=Counter(x["type"] for row in local for x in row["functions"])
  intent_counts=Counter(row["intent"] for row in local)
  paragraph_rows.append({"paragraph_index":pi,"sentence_count":len(local),
    "dominant_function":function_counts.most_common(1)[0][0] if function_counts else "unspecified",
    "intent_counts":dict(intent_counts),"keywords":_keywords(paragraph)})
 # A keyword map offers candidates, not a claim of perfect topic extraction.
 frequency=Counter(k for row in paragraph_rows for k in row["keywords"])
 topic_terms=[k for k,_ in frequency.most_common(15)]
 return {"analyzer":"arabic_content_understanding_v1","paragraphs":paragraph_rows,
  "sentences":sentence_rows,"topic_candidates":topic_terms,
  "numeric_entities":all_numbers,"date_candidates":all_dates,
  "summary":{"sentence_count":len(sentence_rows),
   "function_counts":dict(Counter(x["type"] for row in sentence_rows for x in row["functions"])),
   "intent_counts":dict(Counter(row["intent"] for row in sentence_rows)),
   "sentences_with_negation":sum(bool(x["negation_markers"]) for x in sentence_rows),
   "sentences_with_modality":sum(bool(x["modality"]) for x in sentence_rows)},
  "limitations":["التحليل قائم على قرائن لغوية وقواعد قابلة للتفسير، وليس إعرابًا أو تحليلًا صرفيًا كاملًا.",
   "الأسماء والموضوعات والأرقام المرشحة تحتاج مراجعة؛ ولا تُستخدم وحدها لتغيير النص أو حذف بيانات."],
  "integrity":{"source_text_modified":False,"text_rewritten":False}}
