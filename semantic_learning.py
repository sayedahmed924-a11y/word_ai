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
def infer_document_type(text, filename=""):
    source = (str(filename) + " " + str(text)).casefold()
    scores = {label: sum(2 if phrase in str(filename).casefold() else 1
                         for phrase in terms if phrase.casefold() in source)
              for label, terms in KEYWORDS.items()}
    label = max(scores, key=scores.get)
    return label if scores[label] >= 2 else "مستند عام"

def text_vector(text):
    tokens = re.findall(r"[\w\u0600-\u06ff]+", (text or "").casefold(), flags=re.UNICODE)
    values = [0.0] * FEATURES
    grams = tokens + [tokens[i] + "_" + tokens[i+1] for i in range(len(tokens)-1)]
    for token in grams:
        digest = hashlib.sha256(token.encode("utf-8", "ignore")).digest()
        index = int.from_bytes(digest[:4], "big") % FEATURES
        sign = 1.0 if digest[4] & 1 else -1.0
        values[index] += sign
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
            "validation_count":len(validation),"validation_accuracy":validation_accuracy,\n            "confusion_matrix":confusion,"per_class_metrics":per_class,
            "loss":round(loss,6),"model":{"layers":layers}}

def predict_classifier(payload, text):
    if not payload or not payload.get("available") or not payload.get("model"):
        return None
    values = text_vector(text)
    for li,layer in enumerate(payload["model"]["layers"]):
        z=[sum(w*v for w,v in zip(row,values))+b for row,b in zip(layer["w"],layer["b"])]
        values=_softmax(z) if li==len(payload["model"]["layers"])-1 else [math.tanh(max(-10,min(10,v))) for v in z]
    index=max(range(len(values)),key=lambda i:values[i])
    return {"document_type":payload["labels"][index],"confidence":round(values[index],4)}
