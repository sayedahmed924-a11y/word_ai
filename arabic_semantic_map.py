"""Explainable semantic map for Arabic documents.

Combines existing lexical, discourse, reference and word-sense signals into a
reviewable graph. Table analysis is structural and deliberately avoids
assuming that the first row is a header. No source text is rewritten.
"""
from __future__ import annotations
import re
from collections import Counter

_WORD = re.compile(r"[\\u0600-\\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_STOP = {"من","في","على","الى","إلى","عن","مع","هذا","هذه","ذلك","تلك","التي","الذي",
 "هو","هي","كان","كانت","يكون","تكون","تم","قد","ما","لا","لم","لن","ان","أن","ثم",
 "او","أو","و","ف","ب","ل","كل","بعض","بين","عند","كما","حيث","بعد","قبل","حتى",
 "اذا","إذا","هناك","هنا","به","لها","الذي","التي"}

def _norm(value):
    value = str(value or "").casefold()
    return value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي","ؤ":"و","ئ":"ي"}))

def _terms(value):
    return [x for x in _WORD.findall(_norm(value)) if len(x)>2 and x not in _STOP]

def analyze_tables(tables):
    results=[]
    for ti, table in enumerate(tables or []):
        rows=[[str(cell or "").strip() for cell in row] for row in (table or [])]
        nonempty=[row for row in rows if any(cell for cell in row)]
        width=max((len(row) for row in rows),default=0)
        first=nonempty[0] if nonempty else []
        header_candidate=bool(first and all(first) and len(first)>=2 and
            len({_norm(x) for x in first})==len(first))
        column_profiles=[]
        for ci in range(width):
            values=[row[ci] for row in rows if ci<len(row) and row[ci]]
            column_profiles.append({"column_index":ci,"nonempty_cells":len(values),
              "numeric_cells":sum(bool(re.fullmatch(r"[0-9٠-٩,./%-]+",x.strip())) for x in values),
              "distinct_values":len({_norm(x) for x in values})})
        results.append({"table_index":ti,"row_count":len(rows),"nonempty_row_count":len(nonempty),
          "column_count":width,"header_candidate":header_candidate,
          "header_candidate_values":first if header_candidate else [],
          "column_profiles":column_profiles,
          "row_type":"tabular_data_candidate" if len(nonempty)>1 and width>1 else "simple_or_layout_table",
          "review_required":not header_candidate,
          "rows":rows})
    return {"analyzer":"arabic_table_structure_v1","tables":results,
      "table_count":len(results),"integrity":{"source_text_modified":False,"text_rewritten":False},
      "limitations":["اكتشاف صف العناوين احتمالي؛ قد تكون الجداول بلا عناوين أو تستخدم أول صف كبيانات.",
       "لم يتم استنتاج معنى الأعمدة اعتمادًا على الأرقام وحدها."]}

def build_semantic_map(paragraphs, content_understanding=None, context_analysis=None,
                       word_sense_analysis=None, reference_analysis=None,
                       discourse_flow=None, tables=None):
    texts=[str(x or "") for x in paragraphs]
    nodes=[]; edges=[]
    for i,text in enumerate(texts):
        if text.strip():
            nodes.append({"id":f"p{i}","type":"paragraph","index":i,"text":text,
              "keywords":_terms(text)[:12]})
    # Explicit discourse links between adjacent paragraphs.
    for link in (context_analysis or {}).get("paragraph_links",[]):
        edges.append({"from":f"p{link['from_paragraph']}","to":f"p{link['to_paragraph']}",
          "relation":link.get("relation","uncertain"),"confidence":link.get("confidence",0),
          "evidence":link.get("marker") or "lexical_overlap"})
    # Sentence-level discourse transitions remain evidence-based.
    for item in (discourse_flow or {}).get("sentences",[]):
        transitions=item.get("discourse_transitions",[])
        if transitions:
            edges.append({"from":f"s{item['sentence_index']-1}" if item["sentence_index"] else None,
              "to":f"s{item['sentence_index']}","relation":transitions[0],
              "confidence":"marker_detected","evidence":"explicit discourse marker"})
    # Repeated content terms become concept candidates, not asserted entities.
    locations={}
    for i,text in enumerate(texts):
        for term in set(_terms(text)):
            locations.setdefault(term,[]).append(i)
    concepts=[{"id":f"c{n}","label":term,"paragraph_indices":indices,
       "frequency":sum(_terms(texts[i]).count(term) for i in indices),
       "status":"topic_candidate"}
       for n,(term,indices) in enumerate(sorted(locations.items(),key=lambda kv:(-len(kv[1]),kv[0])))
       if len(indices)>1][:30]
    senses=(word_sense_analysis or {}).get("results",[])
    refs=(reference_analysis or {}).get("references",[])
    table_map=analyze_tables(tables or [])
    summary={
      "paragraph_nodes":len(nodes),"discourse_edges":len(edges),
      "repeated_topic_candidates":len(concepts),
      "resolved_word_senses":sum(x.get("status")=="resolved" for x in senses),
      "ambiguous_word_senses":sum(x.get("status")=="ambiguous" for x in senses),
      "resolved_references":sum(x.get("status")=="resolved" for x in refs),
      "unresolved_or_ambiguous_references":sum(x.get("status")!="resolved" for x in refs),
      "tables":table_map["table_count"]}
    return {"analyzer":"arabic_semantic_map_v1","nodes":nodes,"edges":edges,
      "concept_candidates":concepts,"word_sense_review":senses,
      "reference_review":refs,"table_analysis":table_map,"summary":summary,
      "integrity":{"source_text_modified":False,"text_rewritten":False},
      "limitations":["العلاقات بين الفقرات تعتمد على أدوات الربط والتداخل اللفظي، وليست فهمًا يقينيًا للسببية.",
       "المفاهيم المتكررة مرشحات موضوعية وليست كيانات مسماة مؤكدة.",
       "الإحالة النحوية ومعنى الكلمة قد يحتاجان مراجعة بشرية."]}
