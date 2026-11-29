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
    # Bound work on 4GB PCs and avoid one large category dominating training.
    balanced = []
    for label in classes:
        rows = grouped[label]
        if len(rows) > MAX_PER_CLASS:
            step = (len(rows) - 1) / (MAX_PER_CLASS - 1)
            rows = [rows[round(i * step)] for i in range(MAX_PER_CLASS)]
        balanced.extend((text_vector(text), classes.index(label)) for text in rows)
    x = balanced
    rng = random.Random(seed)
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
    return {"available":True,"algorithm":"supervised_deep_mlp","features":FEATURES,
            "hidden":list(HIDDEN),"labels":classes,"epochs":epochs,"sample_count":len(x),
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
