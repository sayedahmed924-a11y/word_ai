"""Generate a deterministic, diverse 100,000-file Arabic DOCX training corpus.

All content is synthetic and explicitly marked as training material. The generator
uses the existing professionally formatted DOCX renderer and creates files in
100 batches to avoid one huge flat directory.
"""
from __future__ import annotations
import argparse
import csv
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from build_extended_word_library import FAMILIES, PALETTES, make_docx

INTRO = [
    "يعرض هذا المستند بيانات توضيحية لتنظيم العمل ومراجعة النتائج وفق خطوات محددة.",
    "يهدف النموذج إلى توحيد عرض المعلومات وتسهيل الوصول إلى العناصر الأساسية.",
    "توضح الفقرات التالية نطاق الإجراء والمسؤوليات ومخرجات المراجعة.",
    "يعتمد هذا المثال على بيانات افتراضية لتوضيح بنية المستند وأساليب عرضه.",
    "تساعد البنية الموحدة على قراءة المعلومات ومقارنتها والتحقق من اكتمالها.",
    "يتناول المستند مجموعة من النقاط التنظيمية مع توضيح سياق كل نقطة.",
    "تم إعداد هذا المثال لتدريب محرك التنسيق على أنماط عربية متنوعة.",
    "تُعرض العناصر بترتيب منطقي يميز العناوين عن الشرح والقوائم والجداول.",
]
DETAIL = [
    "تبدأ المراجعة بتحديد المصدر ثم فحص الحقول ومقارنة القيم وتسجيل الملاحظات.",
    "تشمل المتابعة تحديد المسؤول والموعد والحالة والمرجع المرتبط بكل إجراء.",
    "تُرتب البيانات في مجموعات واضحة مع الحفاظ على تسلسلها وسياقها الأصلي.",
    "تُراجع النتائج قبل الحفظ، وتُسجل التغييرات دون تعديل المعنى أو حذف البيانات.",
    "تتضمن العملية فحص المستندات الداعمة وتوثيق النواقص وبيان الإجراء المطلوب.",
    "يُستخدم الجدول لتلخيص البنود، بينما توضح الفقرات خلفية كل بند ونتيجته.",
    "تُحدد الأولوية بحسب طبيعة الطلب، وتُحفظ الملاحظات في سجل قابل للمراجعة.",
    "تُعرض المؤشرات في صورة مختصرة ثم تتبعها تفاصيل تشرح طريقة الوصول إليها.",
]
CONCLUSION = [
    "تُعتمد النتيجة بعد استكمال المراجعة والتحقق من صحة المصدر.",
    "تظل جميع القيم الواردة افتراضية ولا تمثل سجلات حقيقية.",
    "يساعد توحيد التنسيق على رفع الوضوح مع الحفاظ الكامل على المحتوى.",
    "تُحفظ النسخة النهائية بعد التأكد من اكتمال العناصر المطلوبة.",
    "تُحال الملاحظات غير المحسومة إلى المختص قبل اعتماد المستند.",
    "تستخدم هذه الصياغة لأغراض التدريب واختبار فهم بنية المستند فقط.",
]
TITLES = [
    "تقرير متابعة الأعمال والإجراءات",
    "نموذج مراجعة البيانات والمستندات",
    "بيان تنظيم السجلات وموقف التنفيذ",
    "محضر متابعة البنود والقرارات",
    "دراسة تنظيم المعلومات الإدارية",
    "كشف متابعة العناصر الأساسية",
    "خطة تنفيذ ومراجعة الإجراءات",
    "تعليمات استكمال ومراجعة الطلبات",
    "ملخص نتائج الفحص والتحقق",
    "نموذج توثيق الأعمال المنجزة",
]
DETAIL_TAGS = [
    "رقم مرجعي افتراضي: DEMO-0000",
    "الحالة: تجريبي — الجهة: وحدة التدريب",
    "تاريخ افتراضي: 2026/01/01 — الإصدار: 1",
    "المسؤول: موظف افتراضي — الأولوية: عادية",
    "المصدر: مثال تدريبي — لا يعتمد رسميًا",
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=20261204)
    parser.add_argument("--output", default=str(HERE / "generated" / "word_100k"))
    parser.add_argument("--batch-size", type=int, default=1000)
    args = parser.parse_args()
    if args.count < 1 or args.batch_size < 1:
        raise SystemExit("--count و --batch-size يجب أن يكونا أكبر من صفر")
    rng = random.Random(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.csv"
    with manifest_path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["id", "file", "family", "palette", "variant", "synthetic"])
        for n in range(args.count):
            family_index = (n + rng.randrange(len(FAMILIES))) % len(FAMILIES)
            key, family, base_title, _, _, _ = FAMILIES[family_index]
            palette_index = rng.randrange(len(PALETTES))
            variant = rng.randrange(2)
            title = rng.choice(TITLES) + " — " + base_title
            intro = rng.choice(INTRO)
            detail = rng.choice(DETAIL) + "\\n" + rng.choice(DETAIL_TAGS)
            conclusion = rng.choice(CONCLUSION)
            batch = n // args.batch_size + 1
            folder = out / f"batch_{batch:03d}"
            folder.mkdir(exist_ok=True)
            filename = f"ar_{n + 1:06d}_{key}.docx"
            make_docx(folder / filename, family, title, intro, detail, conclusion,
                      PALETTES[palette_index], variant)
            writer.writerow([n + 1, f"batch_{batch:03d}/{filename}", family,
                             PALETTES[palette_index][0], variant + 1, "true"])
            if (n + 1) % 1000 == 0:
                print(f"Generated {n + 1}/{args.count} DOCX", flush=True)
    print(f"تم إنشاء {args.count} ملف Word منسق داخل: {out}")
    print("كل الملفات اصطناعية وبها علامة تدريبية، ولا تتضمن بيانات شخصية حقيقية.")

if __name__ == "__main__":
    main()
