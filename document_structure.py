"""Document-level structure analysis for Arabic articles and reports.
Groups paragraph signals into a cautious outline without changing source text.
"""
from __future__ import annotations
import re
from collections import Counter

_MARKERS = {
 "introduction":("مقدمة","تمهيد","نبذة تمهيدية","في البداية"),
 "evidence":("الدليل","الأدلة","الشواهد","تشير البيانات","وفقا للنتائج","وفقاً للنتائج"),
 "results":("النتائج","نتائج الدراسة","توصلت الدراسة","أسفرت النتائج"),
 "recommendations":("التوصيات","نوصي","يوصى","من الضروري","ينبغي"),
 "conclusion":("الخاتمة","الخلاصة","في الختام","ختاما","ختاماً","نستنتج"),
 "references":("المراجع","المصادر","قائمة المراجع","bibliography","references"),
}
_LABELS={"introduction":"مقدمة","background":"تمهيد وسياق","development":"شرح وتطوير الفكرة",
 "evidence":"أدلة وشواهد","results":"نتائج","recommendations":"توصيات",
 "conclusion":"خاتمة","references":"مراجع"}
_ORDER=["introduction","background","development","evidence","results","recommendations","conclusion","references"]

def _norm(text):
 value=str(text or "").casefold()
 value=re.sub(r"[\u064b-\u065f\u0670\u0640]","",value)
 value=value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي"}))
 return re.sub(r"\s+"," ",value).strip()

def _heading_role(text, role):
 norm=_norm(text).strip(" :：-—")
 for section,markers in _MARKERS.items():
  if any(norm==_norm(marker) or norm.startswith(_norm(marker)+" ") for marker in markers):
   return section
 if role=="intro": return "introduction"
 if role=="conclusion": return "conclusion"
 if role=="reference": return "references"
 return None

def analyze_document_structure(paragraphs):
 """Infer contiguous document sections from explicit headings and weak cues."""
 nonempty=[p for p in paragraphs if str(p.get("text","")).strip()]
 if not nonempty:
  return {"analyzer":"arabic_document_structure_v1","sections":[],"paragraph_roles":[],
   "sequence_warnings":[],"summary":{"section_count":0,"unassigned_paragraphs":0},
   "integrity":{"source_text_modified":False,"text_rewritten":False},
   "limitations":["لا يوجد نص كافٍ لتحليل بنية المستند."]}
 assignments={}
 for p in nonempty:
  idx=int(p.get("index",0)); section=_heading_role(str(p.get("text","")),str(p.get("role","")))
  if section: assignments[idx]=(section,0.90,"عنوان أو مؤشر قسم صريح")
 title_indices=[int(p.get("index",0)) for p in nonempty if p.get("role")=="title"]
 first_title=min(title_indices) if title_indices else int(nonempty[0].get("index",0))
 first_body=next((p for p in nonempty if int(p.get("index",0))>first_title and
  p.get("role") not in {"section_heading","subheading","caption","reference"}),None)
 if first_body:
  assignments.setdefault(int(first_body.get("index",0)),("introduction",0.66,"موضع افتتاحي بعد العنوان؛ يحتاج مراجعة"))
 current="development"; current_confidence=0.52; current_evidence="فقرة متن بين أقسام معروفة"
 paragraph_roles=[]
 for p in nonempty:
  idx=int(p.get("index",0))
  if idx in assignments:
   current,current_confidence,current_evidence=assignments[idx]
   role,confidence,evidence=assignments[idx]
  else:
   role=current; confidence=current_confidence if current!="development" else 0.52
   evidence=current_evidence if current!="development" else "فقرة متن بين أقسام معروفة"
   if p.get("role")=="conclusion": role,confidence,evidence="conclusion",0.88,"تصنيف خاتمة على مستوى الفقرة"
   elif p.get("role")=="reference": role,confidence,evidence="references",0.88,"صيغة مرجع أو رابط"
   elif p.get("role")=="intro": role,confidence,evidence="introduction",0.78,"تصنيف فقرة افتتاحية"
  paragraph_roles.append({"paragraph_index":idx,"section_role":role,"section_label":_LABELS[role],
   "confidence":round(confidence,2),"evidence":evidence,"requires_review":confidence<0.80})
 sections=[]
 for item in paragraph_roles:
  role=item["section_role"]
  if not sections or sections[-1]["role"]!=role:
   sections.append({"section_index":len(sections),"role":role,"label":_LABELS[role],
    "start_paragraph":item["paragraph_index"],"end_paragraph":item["paragraph_index"],
    "paragraph_indices":[item["paragraph_index"]],"confidence":item["confidence"],
    "evidence":[item["evidence"]],"requires_review":item["requires_review"]})
  else:
   section=sections[-1]; section["end_paragraph"]=item["paragraph_index"]
   section["paragraph_indices"].append(item["paragraph_index"])
   section["confidence"]=min(section["confidence"],item["confidence"])
   if item["evidence"] not in section["evidence"]: section["evidence"].append(item["evidence"])
   section["requires_review"]=section["requires_review"] or item["requires_review"]
 present=[s["role"] for s in sections]
 positions=[_ORDER.index(role) for role in present if role in _ORDER]
 warnings=[]
 if positions!=sorted(positions): warnings.append("ترتيب بعض أقسام المستند غير معتاد؛ لا يُعد ذلك خطأً بالضرورة.")
 if "conclusion" not in present: warnings.append("لم تُكتشف خاتمة صريحة؛ قد تكون موجودة بصياغة غير نمطية.")
 if "references" in present and present[-1]!="references": warnings.append("ظهور محتوى بعد قسم المراجع؛ راجع موضعه.")
 counts=Counter(x["section_role"] for x in paragraph_roles)
 return {"analyzer":"arabic_document_structure_v1","sections":sections,"paragraph_roles":paragraph_roles,
  "sequence_warnings":warnings,"summary":{"section_count":len(sections),"paragraphs_classified":len(paragraph_roles),
  "unassigned_paragraphs":0,"roles":dict(counts),"sections_requiring_review":sum(s["requires_review"] for s in sections)},
  "integrity":{"source_text_modified":False,"text_rewritten":False},
  "limitations":["التحليل يعتمد على العناوين والمؤشرات اللغوية ومواضع الفقرات؛ لا يثبت المعنى الكامل.",
   "التصنيف الافتراضي لمتن المستند منخفض الثقة ولا ينبغي تحويله إلى عناوين تلقائيًا.",
   "غياب قسم لا يعني وجود خطأ؛ تختلف بنية المقالات والتقارير والأبحاث."]}
