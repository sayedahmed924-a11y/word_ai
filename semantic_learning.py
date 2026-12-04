"""Offline supervised deep neural classifier for document-template selection."""
from __future__ import annotations
import hashlib
import math
import random
import re

FEATURES = 192
HIDDEN = (96, 48)
MIN_PER_CLASS = 2
MAX_PER_CLASS = 32
LABELS = (
    "تقرير إداري", "مستند شؤون طلاب", "محضر اجتماع",
    "كشف بيانات", "مستند مالي", "خطاب رسمي", "مستند عام",
)
KEYWORDS = {
    "تقرير إداري": ("تقرير", "ملخص", "توصيات", "نتائج", "الإجراءات", "مقدمة", "خاتمة"),
    "مستند شؤون طلاب": ("طالب", "الطلاب", "الاسم", "الفرقة", "القسم", "القيد", "النتيجة", "شؤون الطلاب"),
    "محضر اجتماع": ("محضر", "اجتماع", "الحضور", "جدول الأعمال", "التوصيات", "القرارات"),
    "كشف بيانات": ("الاسم", "الرقم الجامعي", "المجموع", "التقدير", "الدرجة", "البيان"),
    "مستند مالي": ("رسوم", "مبلغ", "إجمالي", "خصم", "مدفوع", "متبقي", "جنيه", "توريد"),
    "خطاب رسمي": ("السيد", "تحية طيبة", "نحيط سيادتكم", "يرجى", "وتفضلوا", "الموضوع"),
    "مستند عام": (),
}
def normalize_arabic(text):
    """Normalize Arabic spelling for analysis only; never modify the source document."""
    value = str(text or "").casefold()
    value = re.sub(r"[\\u064b-\\u065f\\u0670\\u0640]", "", value)
    value = value.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي", "ؤ": "و", "ئ": "ي",
    }))
    value = re.sub(r"[^\\w\\u0600-\\u06ff]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\\s+", " ", value).strip()


def _keyword_scores(text, filename=""):
    body, file_text = normalize_arabic(text), normalize_arabic(filename)
    scores = {}
    for label, terms in KEYWORDS.items():
        score = 0.0
        for phrase in terms:
            term = normalize_arabic(phrase)
            if term and term in body:
                score += 1.0 + min(1.0, len(term.split()) * 0.25)
            if term and term in file_text:
                score += 1.5
        scores[label] = score
    if re.search(r"(?:الرقم الجامعي|رقم الطالب).{0,50}(?:الاسم|الفرقة)|الاسم.{0,40}(?:الرقم|الدرجة)", body):
        scores["كشف بيانات"] += 2.0
    if re.search(r"(?:اجمالي|المتبقي|المدفوع|الخصم).{0,35}(?:جنيه|مبلغ|رسوم)", body):
        scores["مستند مالي"] += 2.0
    if re.search(r"(?:السيد|السادة).{0,45}(?:تحية طيبة|وبعد)", body):
        scores["خطاب رسمي"] += 2.0
    if "محضر" in body and ("الحضور" in body or "جدول الاعمال" in body):
        scores["محضر اجتماع"] += 2.0
    return scores


def infer_document_type(text, filename=""):
    ranked = sorted(_keyword_scores(text, filename).items(), key=lambda item: item[1], reverse=True)
    if not ranked or ranked[0][1] < 2.0:
        return "مستند عام"
    if len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.35 and ranked[0][1] < 3.0:
        return "مستند عام"
    return ranked[0][0]


def _legacy_text_vector(text):
    tokens = re.findall(r"[\w\u0600-\u06ff]+", (text or "").casefold(), flags=re.UNICODE)
    values = [0.0] * FEATURES
    grams = tokens + [tokens[i] + "_" + tokens[i+1] for i in range(len(tokens)-1)]
    for token in grams:
        digest = hashlib.sha256(token.encode("utf-8", "ignore")).digest()
        index = int.from_bytes(digest[:4], "big") % FEATURES
        values[index] += 1.0 if digest[4] & 1 else -1.0
    norm = math.sqrt(sum(x*x for x in values)) or 1.0
    return [x / norm for x in values]


def text_vector(text, version=2):
    """Compact hybrid word and Arabic character n-gram representation."""
    if version == 1:
        return _legacy_text_vector(text)
    tokens = normalize_arabic(text).split()
    values = [0.0] * FEATURES
    features = []
    features.extend(("w:" + token, 1.0) for token in tokens)
    features.extend(("b:" + tokens[i] + "_" + tokens[i+1], 0.8)
                    for i in range(len(tokens)-1))
    for token in tokens:
        padded = "^" + token + "$"
        for n in (3, 4):
            features.extend(("c:" + padded[i:i+n], 0.28)
                            for i in range(max(0, len(padded)-n+1)))
    for feature, weight in features:
        digest = hashlib.blake2b(feature.encode("utf-8", "ignore"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % FEATURES
        sign = 1.0 if digest[4] & 1 else -1.0
        values[index] += sign * weight
    norm = math.sqrt(sum(x*x for x in values)) or 1.0
    return [x / norm for x in values]

def _softmax(values):
    peak = max(values)
    exps = [math.exp(max(-30.0, min(0.0, x-peak))) for x in values]
    total = sum(exps) or 1.0
    return [x/total for x in exps]

def train_classifier(samples, epochs=20, seed=23):
    grouped = {}
    for sample in samples:
        label = sample.get("document_type")
        text = sample.get("training_text", "")
        if label in LABELS and len(re.findall(r"\w+", text)) >= 3:
            grouped.setdefault(label, []).append(text)
    classes = [label for label, rows in grouped.items() if len(rows) >= MIN_PER_CLASS and label != "مستند عام"]
    if len(classes) < 2:
        return {"available": False, "reason": "يلزم نموذجان نصيان على الأقل لكل فئة، وفئتان مختلفتان على الأقل.", "sample_count": sum(map(len, grouped.values()))}
    # Reserve a stratified holdout set when a category has enough examples.
    # This gives a real unseen-example score rather than reporting training accuracy.
    rng = random.Random(seed)
    balanced = []
    validation = []
    for label in classes:
        rows = list(grouped[label])
        rng.shuffle(rows)
        if len(rows) >= 5:
            holdout_count = max(1, int(round(len(rows) * 0.20)))
            validation_rows = rows[:holdout_count]
            training_rows = rows[holdout_count:]
            validation.extend((text_vector(text), classes.index(label)) for text in validation_rows)
        else:
            training_rows = rows
        if len(training_rows) > MAX_PER_CLASS:
            step = (len(training_rows) - 1) / (MAX_PER_CLASS - 1)
            training_rows = [training_rows[round(i * step)] for i in range(MAX_PER_CLASS)]
        balanced.extend((text_vector(text), classes.index(label)) for text in training_rows)
    x = balanced
    dims = (FEATURES,) + HIDDEN + (len(classes),)
    layers = []
    for fan_in, fan_out in zip(dims, dims[1:]):
        scale = math.sqrt(2.0/(fan_in+fan_out))
        layers.append({"w":[[rng.uniform(-scale,scale) for _ in range(fan_in)] for _ in range(fan_out)],"b":[0.0]*fan_out})
    lr = 0.035
    loss = 0.0
    for _ in range(epochs):
        rng.shuffle(x)
        total = 0.0
        for values, target in x:
            acts = [values]
            current = values
            for li, layer in enumerate(layers):
                z = [sum(w*v for w,v in zip(row,current))+b for row,b in zip(layer["w"],layer["b"])]
                current = _softmax(z) if li == len(layers)-1 else [math.tanh(max(-10,min(10,v))) for v in z]
                acts.append(current)
            probs = acts[-1]
            total -= math.log(max(1e-9, probs[target]))
            delta = list(probs)
            delta[target] -= 1.0
            for li in range(len(layers)-1,-1,-1):
                layer = layers[li]
                prev = acts[li]
                dz = delta if li == len(layers)-1 else [d*(1-a*a) for d,a in zip(delta,acts[li+1])]
                prev_delta = [sum(layer["w"][j][i]*dz[j] for j in range(len(dz))) for i in range(len(prev))]
                for j,row in enumerate(layer["w"]):
                    for i in range(len(row)):
                        row[i] -= lr*dz[j]*prev[i]
                    layer["b"][j] -= lr*dz[j]
                delta = prev_delta
        loss = total/len(x)
    correct = 0
    confusion = [[0 for _ in classes] for _ in classes]
    for values, target in validation:
        current = values
        for li, layer in enumerate(layers):
            z = [sum(w*v for w,v in zip(row,current))+b for row,b in zip(layer["w"],layer["b"])]
            current = _softmax(z) if li == len(layers)-1 else [math.tanh(max(-10,min(10,v))) for v in z]
        predicted = max(range(len(current)), key=lambda i: current[i])
        confusion[target][predicted] += 1
        if predicted == target:
            correct += 1
    validation_accuracy = round(correct / len(validation), 4) if validation else None
    per_class = {}
    for index, label in enumerate(classes):
        true_positive = confusion[index][index]
        support = sum(confusion[index])
        predicted_count = sum(confusion[row][index] for row in range(len(classes)))
        per_class[label] = {
            "precision": round(true_positive / predicted_count, 4) if predicted_count else 0.0,
            "recall": round(true_positive / support, 4) if support else 0.0,
            "support": support,
        }
    return {"available":True,"algorithm":"supervised_deep_mlp","features":FEATURES,
            "hidden":list(HIDDEN),"labels":classes,"epochs":epochs,"sample_count":len(x),
            "validation_count":len(validation),"validation_accuracy":validation_accuracy,
            "confusion_matrix":confusion,"per_class_metrics":per_class,
            "loss":round(loss,6),"feature_version":2,"model":{"layers":layers,"feature_version":2}}

def predict_classifier(payload, text, filename=""):
    """Combine learned probabilities with explainable lexical evidence."""
    if not payload or not payload.get("available") or not payload.get("model"):
        return None
    feature_version = payload["model"].get("feature_version", 1)
    activations = text_vector(text, version=feature_version)
    for li, layer in enumerate(payload["model"]["layers"]):
        z = [sum(w*v for w, v in zip(row, activations)) + b
             for row, b in zip(layer["w"], layer["b"])]
        activations = (_softmax(z) if li == len(payload["model"]["layers"])-1
                       else [math.tanh(max(-10, min(10, v))) for v in z])
    labels = list(payload.get("labels", []))
    if not labels or len(labels) != len(activations):
        return None
    model_probs = list(activations)
    lexical = _keyword_scores(text, filename)
    lexical_values = [lexical.get(label, 0.0) for label in labels]
    peak = max(lexical_values) if lexical_values else 0.0
    lexical_probs = (_softmax([min(8.0, value-peak) * 0.85 for value in lexical_values])
                     if peak else [1.0/len(labels)] * len(labels))
    combined = [0.78*m + 0.22*k for m, k in zip(model_probs, lexical_probs)]
    order = sorted(range(len(combined)), key=lambda i: combined[i], reverse=True)
    best = order[0]
    margin = combined[best] - (combined[order[1]] if len(order) > 1 else 0.0)
    normalized = normalize_arabic(text)
    evidence = [term for term in KEYWORDS.get(labels[best], ())
                if normalize_arabic(term) in normalized]
    confidence = combined[best]
    if not evidence and lexical[labels[best]] == 0:
        confidence *= 0.82
    return {
        "document_type": labels[best],
        "confidence": round(confidence, 4),
        "margin": round(margin, 4),
        "needs_review": confidence < 0.58 or margin < 0.12,
        "evidence": evidence[:8],
        "model_confidence": round(model_probs[best], 4),
    }
