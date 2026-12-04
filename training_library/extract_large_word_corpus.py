"""Extract a balanced, privacy-preserving sample from a large generated DOCX corpus."""
from __future__ import annotations
import argparse, json, random, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract_word_role_training import extract

ROLES = ("title","heading","paragraph","bullet_item","numbered_item","list_item",
         "implicit_list_item","table_candidate","table_row_candidate","caption","quote")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input-dir", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--max-per-role", type=int, default=2000)
    p.add_argument("--seed", type=int, default=73)
    a=p.parse_args()
    root=Path(a.input_dir)
    files=sorted(root.rglob("*.docx"))
    if not files: raise SystemExit("لم يتم العثور على ملفات DOCX")
    rng=random.Random(a.seed)
    reservoirs={r:[] for r in ROLES}
    seen={r:set() for r in ROLES}
    counts=Counter()
    for i,path in enumerate(files,1):
        for item in extract(path):
            role=item["role"]
            if role not in reservoirs: continue
            sig=(tuple(item["features"]),tuple(item["previous_features"]),tuple(item["following_features"]))
            if sig in seen[role]: continue
            seen[role].add(sig)
            counts[role]+=1
            bucket=reservoirs[role]
            if len(bucket)<a.max_per_role: bucket.append(item)
            else:
                j=rng.randrange(counts[role])
                if j<a.max_per_role: bucket[j]=item
        if i%5000==0: print(f"Scanned {i}/{len(files)} DOCX",flush=True)
    examples=[x for role in ROLES for x in reservoirs[role]]
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps({"version":2,"dataset_type":"synthetic_100k_docx_role_training",
        "source_documents":len(files),"unique_examples_seen_by_role":dict(counts),
        "examples_per_role":{r:len(reservoirs[r]) for r in ROLES},
        "examples":examples},ensure_ascii=False),encoding="utf-8")
    print("DOCX scanned:",len(files))
    print("Unique role examples sampled:",len(examples))
    print("Per-role:",json.dumps({r:len(reservoirs[r]) for r in ROLES},ensure_ascii=False))
if __name__=="__main__": main()
