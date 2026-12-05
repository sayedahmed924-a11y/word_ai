"""Offline Arabic report-type classifier and explainable recommendations."""
from __future__ import annotations
import json
import re
from pathlib import Path
from arabic_report_catalog import REPORT_CATALOG, get_report_profile

MODEL_PATH = Path(__file__).with_name("models") / "arabic_report_classifier.joblib"

def normalize_arabic(value: str) -> str:
    value = str(value or "").casefold()
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    value = value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي","ؤ":"و","ئ":"ي"}))
    return re.sub(r"\s+", " ", value).strip()

def _rule_scores(text: str) -> list[dict]:
    normalized = normalize_arabic(text)
    scored = []
    for name, item in REPORT_CATALOG.items():
        score, evidence = 0, []
        for section in item["sections"]:
            token = normalize_arabic(section)
            if token and token in normalized:
                score += 2
                evidence.append(section)
        for token in name.split():
            token = normalize_arabic(token)
            if len(token) > 2 and token in normalized:
                score += 1
                evidence.append(token)
        scored.append({"report_type":name,"score":score,"evidence":evidence[:8]})
    return sorted(scored, key=lambda x:x["score"], reverse=True)

def classify_report(text: str, model_path: str | Path | None = None) -> dict:
    """Classify a report. ML model is optional; rules remain the offline fallback."""
    path = Path(model_path) if model_path else MODEL_PATH
    rules = _rule_scores(text)
    ml_prediction, ml_confidence = None, None
    if path.exists():
        try:
            import joblib
            model = joblib.load(path)
            probabilities = model.predict_proba([text])[0]
            best = int(probabilities.argmax())
            ml_prediction = str(model.classes_[best])
            ml_confidence = float(probabilities[best])
        except Exception:
            # A broken/incompatible model must not stop formatting.
            pass
    best_rule = rules[0] if rules else {"report_type":"مستند عام","score":0,"evidence":[]}
    if ml_prediction and ml_confidence is not None and ml_confidence >= 0.48:
        chosen, confidence, source = ml_prediction, ml_confidence, "trained_model"
    else:
        chosen = best_rule["report_type"] if best_rule["score"] >= 3 else "مستند عام"
        confidence = min(0.85, best_rule["score"] / 12) if chosen != "مستند عام" else 0.0
        source = "rules_fallback"
    profile = get_report_profile(chosen)
    return {
        "report_type":chosen, "confidence":round(confidence,4), "source":source,
        "needs_review":confidence < 0.62, "evidence":best_rule["evidence"],
        "alternatives":rules[:3], "recommended_template":profile,
        "content_modified":False,
    }
