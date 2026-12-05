"""Local, privacy-preserving feedback for semantic formatting roles."""
from __future__ import annotations
import json
import os
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_PATH = Path.home() / "Documents" / "WordAIFormatter" / "semantic_format_feedback.json"
ALLOWED_ROLES = {"definition","obligation","prohibition","result","conclusion","example","cause","sequence"}

def _load(path):
    try:
        data=json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else {"version":1,"profiles":{}}
    except (OSError,ValueError,TypeError):
        return {"version":1,"profiles":{}}

def record_semantic_feedback(profile_name, role, accepted, feedback_path=None):
    role=str(role or "").strip().lower()
    profile=str(profile_name or "auto").strip()[:80] or "auto"
    if role not in ALLOWED_ROLES:
        raise ValueError("دور دلالي غير معروف.")
    if not isinstance(accepted,bool):
        raise ValueError("يجب تحديد قبول الاقتراح أو رفضه.")
    path=Path(feedback_path or DEFAULT_PATH)
    data=_load(path)
    profiles=data.setdefault("profiles",{})
    item=profiles.setdefault(profile,{})
    counts=item.setdefault(role,{"accepted":0,"rejected":0})
    key="accepted" if accepted else "rejected"
    counts[key]=int(counts.get(key,0))+1
    item[role]=counts
    data["version"]=1
    data["updated_at_utc"]=datetime.now(timezone.utc).isoformat()
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(temp,path)
    return {"profile_name":profile,"role":role,**counts}

def get_semantic_role_preferences(profile_name, feedback_path=None):
    data=_load(feedback_path or DEFAULT_PATH)
    return data.get("profiles",{}).get(str(profile_name or "auto"),{})
