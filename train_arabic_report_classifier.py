"""Train a compact offline Arabic report classifier from a labelled starter corpus.

The generated examples are synthetic scaffolding. Replace/augment them with
approved, anonymized real documents before treating metrics as representative.
"""
from __future__ import annotations
import json
import random
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from arabic_report_catalog import REPORT_CATALOG

OUT = Path(__file__).with_name("models")
OUT.mkdir(exist_ok=True)
RANDOM_SEED = 2026

PREFIXES = ["تقرير عن", "بيان بشأن", "ملخص", "عرض", "متابعة", "دراسة", "نتائج", "بيانات"]
CONNECTORS = ["وذلك خلال الفترة المحددة", "وفق البيانات المتاحة", "بناء على ما تم رصده", "مع بيان الإجراءات والتوصيات", "للعرض واتخاذ اللازم"]
def build_corpus():
    rng = random.Random(RANDOM_SEED)
    texts, labels = [], []
    for label, item in REPORT_CATALOG.items():
        sections = item["sections"]
        for i in range(120):
            chosen = sections[:] if i % 3 == 0 else rng.sample(sections, k=min(len(sections), rng.randint(3, max(3, len(sections)))))
            rng.shuffle(chosen)
            title = rng.choice(PREFIXES) + " " + label
            body = " ".join((rng.choice(["", "بيانات ", "تفاصيل ", "مراجعة "]) + s) for s in chosen)
            tail = " ".join(rng.sample(CONNECTORS, 2))
            texts.append(title + " " + body + " " + tail)
            labels.append(label)
    return texts, labels

def main():
    texts, labels = build_corpus()
    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=RANDOM_SEED, stratify=labels
    )
    features = FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1,2), max_features=18000, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char", ngram_range=(2,5), max_features=26000, min_df=2, sublinear_tf=True)),
    ])
    model = Pipeline([
        ("features", features),
        ("classifier", LogisticRegression(max_iter=700, C=3.0, class_weight="balanced", random_state=RANDOM_SEED)),
    ])
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    accuracy = accuracy_score(y_test, predicted)
    import joblib
    joblib.dump(model, OUT / "arabic_report_classifier.joblib", compress=3)
    metrics = {
        "dataset":"synthetic_starter_corpus",
        "samples":len(texts), "train_samples":len(x_train), "test_samples":len(x_test),
        "classes":len(set(labels)), "accuracy":round(float(accuracy),4),
        "classification_report":classification_report(y_test, predicted, output_dict=True, zero_division=0),
        "confusion_matrix":confusion_matrix(y_test, predicted, labels=sorted(set(labels))).tolist(),
        "labels":sorted(set(labels)),
        "warning":"هذه المقاييس تقيس أمثلة اصطناعية مولدة من القوالب، ولا تمثل أداءً على مستندات واقعية.",
    }
    (OUT / "training_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in metrics.items() if k not in ("classification_report","confusion_matrix")}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
