"""Create a starter Arabic paragraph-role feedback dataset without overwriting user corrections.

Synthetic examples are bootstrap data only. Real corrections can be added by the app later.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from structure_understanding import _hashed_features, default_role_feedback_path

# role, target paragraph, previous context, following context
SEEDS = [
    ("title", "كلية الهندسة", "", "شئون التعليم والطلاب"),
    ("title", "تقرير متابعة شئون الطلاب", "", "للعام الجامعي 2026 2027"),
    ("title", "محضر اجتماع مجلس الكلية", "", "المنعقد يوم الأحد"),
    ("title", "بيان حالة طالب", "", "الاسم: أحمد محمد"),
    ("title", "الخطة الدراسية", "", "الفرقة الإعدادية"),
    ("heading", "مقدمة", "تقرير شئون الطلاب", "يهدف هذا التقرير إلى عرض الموقف"),
    ("heading", "بيانات الطالب", "يرجى مراجعة الملف", "الاسم: أحمد محمد علي"),
    ("heading", "الإجراءات المتبعة", "وبعد الاطلاع على المستندات", "أولا: مراجعة الطلب"),
    ("heading", "النتائج والتوصيات", "تم فحص البيانات", "توصي اللجنة بالموافقة"),
    ("heading", "أحكام عامة", "الباب الأول", "تسري هذه الأحكام على جميع الطلاب"),
    ("paragraph", "يهدف هذا التقرير إلى توضيح الموقف الدراسي والإداري للطالب خلال سنوات قيده بالكلية.", "مقدمة", "وتشمل البيانات نتائج الفرق الدراسية"),
    ("paragraph", "تمت مراجعة المستندات المقدمة ومطابقتها مع السجلات الرسمية المعتمدة.", "الإجراءات المتبعة", "وبناء على ذلك تم إعداد التوصية"),
    ("paragraph", "يبدأ جميع الطلاب بالفرقة الإعدادية ثم يتم توزيع الناجحين على الأقسام وفق القواعد المعتمدة.", "نظام الدراسة", "ويثبت قرار التوزيع في ملف الطالب"),
    ("paragraph", "يتم احتساب الرسوم وفق القواعد المقررة للعام الجامعي محل الاستحقاق.", "المصروفات الدراسية", "ويتم الاحتفاظ بتاريخ كل تعديل"),
    ("paragraph", "يراعى عدم حذف البيانات التاريخية عند تحديث السجل الأكاديمي.", "ضوابط العمل", "وتسجل جميع التعديلات في سجل المراجعة"),
    ("bullet_item", "• مراجعة بيانات الطالب", "المهام المطلوبة", "• مطابقة المستندات"),
    ("bullet_item", "– اعتماد نتيجة المراجعة", "الإجراءات", "– حفظ نسخة من القرار"),
    ("bullet_item", "▪ تحديث بيانات الاتصال", "البيانات المطلوبة", "▪ مراجعة الرقم الجامعي"),
    ("bullet_item", "● أرشفة المستندات", "خطوات العمل", "● تسجيل تاريخ الحفظ"),
    ("bullet_item", "• إخطار الطالب بالنتيجة", "بعد اعتماد الطلب", "• تحديث حالة الطلب"),
    ("numbered_item", "1. استلام الطلب", "الإجراءات المطلوبة", "2. مراجعة المستندات"),
    ("numbered_item", "٢- فحص السجل الأكاديمي", "خطوات المراجعة", "٣- إعداد القرار"),
    ("numbered_item", "أولا: مراجعة البيانات الأساسية", "تتم الإجراءات وفق الترتيب التالي", "ثانيا: مطابقة المستندات"),
    ("numbered_item", "ثانياً: اعتماد النتيجة", "أولا: مراجعة البيانات", "ثالثاً: إخطار صاحب الشأن"),
    ("numbered_item", "3) حفظ نسخة إلكترونية", "2) اعتماد المستند", "4) قيد رقم الصادر"),
    ("list_item", "•", "عناصر القائمة", "مراجعة البيانات"),
    ("list_item", "1.", "تسلسل الخطوات", "استلام الطلب"),
    ("list_item", "٢)", "بنود الإجراء", "فحص المستندات"),
    ("list_item", "-", "متطلبات الملف", "صورة بطاقة الرقم القومي"),
    ("list_item", "▪", "المرفقات", "أصل إيصال السداد"),
    ("implicit_list_item", "مراجعة بيانات القيد", "تتكون المراجعة من عدة عناصر", "مطابقة الرقم الجامعي"),
    ("implicit_list_item", "مطابقة الرقم الجامعي", "مراجعة بيانات القيد", "مراجعة نتيجة الطالب"),
    ("implicit_list_item", "مراجعة نتيجة الطالب", "مطابقة الرقم الجامعي", "اعتماد حالة القيد"),
    ("implicit_list_item", "تحديد القسم المختص", "تبدأ خطوات التوزيع بما يلي", "مراجعة رغبات الطالب"),
    ("implicit_list_item", "اعتماد قرار التوزيع", "مراجعة رغبات الطالب", "إخطار الطالب بالقسم"),
    ("table_candidate", "اسم الطالب: أحمد محمد علي", "بيانات الطالب", "الرقم الجامعي: 20260015"),
    ("table_candidate", "الرقم الجامعي: 20260015", "اسم الطالب: أحمد محمد علي", "الفرقة: الأولى"),
    ("table_candidate", "الفرقة: الأولى", "الرقم الجامعي: 20260015", "القسم: بترول"),
    ("table_candidate", "القسم: فلزات", "بيانات القيد", "الحالة: مستجد"),
    ("table_candidate", "المبلغ المستحق: 2324 جنيه", "بيان المصروفات", "المبلغ المسدد: 1000 جنيه"),
    ("table_row_candidate", "20260015 | أحمد محمد علي | الأولى", "رؤوس أعمدة الجدول", "20260016 | محمود حسن | الثانية"),
    ("table_row_candidate", "20260016 | محمود حسن | الثانية", "20260015 | أحمد محمد علي | الأولى", "20260017 | سارة علي | الثالثة"),
    ("table_row_candidate", "20260017 | سارة علي | الثالثة", "20260016 | محمود حسن | الثانية", "انتهت بيانات الطلاب"),
    ("caption", "جدول رقم 1: توزيع الطلاب على الأقسام", "يوضح الجدول أعداد الطلاب", "القسم | العدد"),
    ("caption", "شكل رقم 2: الهيكل التنظيمي للإدارة", "ويعرض الشكل التالي", "تتكون الإدارة من عدة وحدات"),
    ("caption", "صورة رقم 3: نموذج طلب الالتحاق", "المرفقات", "يرجى استكمال النموذج"),
    ("caption", "رسم رقم 4: دورة اعتماد القرار", "توضح الصورة مسار العمل", "تبدأ الدورة باستلام الطلب"),
    ("caption", "جدول 5: بيان المصروفات الدراسية", "فيما يلي تفاصيل الرسوم", "الفرقة | قيمة الرسوم"),
    ("quote", "«يجب الحفاظ على السجل التاريخي للطالب»", "مبدأ أساسي في إدارة البيانات", "ويطبق ذلك عند كل تحديث"),
    ("quote", "“تسجل جميع القرارات بأرقام متتابعة”", "ضوابط إصدار المستندات", "ويحفظ أصل القرار في الأرشيف"),
    ("quote", "\"لا يجوز تعديل نتيجة معتمدة دون سند رسمي\"", "تنبيه مهم", "ويجب توثيق سبب التعديل"),
    ("quote", "«تبدأ الدراسة بالفرقة الإعدادية لجميع الطلاب»", "قواعد القيد", "ثم يتم التوزيع بعد النجاح"),
    ("quote", "“تعتمد البيانات من مصدرها الرسمي”", "تعليمات المراجعة", "ولا يعتد بالبيانات غير الموثقة"),
]

def build_examples():
    examples = []
    seen = set()
    for role, target, previous, following in SEEDS:
        item = {
            "features": _hashed_features(target),
            "previous_features": _hashed_features(previous),
            "following_features": _hashed_features(following),
            "role": role,
            "synthetic": True,
        }
        signature = (role, tuple(item["features"]), tuple(item["previous_features"]), tuple(item["following_features"]))
        if signature not in seen:
            seen.add(signature)
            examples.append(item)
    return examples

def main():
    parser = argparse.ArgumentParser(description="إنشاء مكتبة أمثلة عربية أولية لتصنيف الفقرات")
    parser.add_argument("--output", default=str(default_role_feedback_path()))
    parser.add_argument("--reset", action="store_true", help="استبدال الملف الحالي (لا تستخدمه إذا كان يحتوي تصحيحات حقيقية)")
    args = parser.parse_args()
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    seeded = build_examples()
    existing = {"version": 1, "examples": []}
    if target.exists() and not args.reset:
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            raise SystemExit("تعذر قراءة ملف التصحيحات الحالي؛ لم يتم استبداله.")
    old = existing.get("examples", []) if isinstance(existing, dict) else []
    signatures = {
        (x.get("role"), tuple(x.get("features", [])), tuple(x.get("previous_features", [])), tuple(x.get("following_features", [])))
        for x in old if isinstance(x, dict)
    }
    added = 0
    for item in seeded:
        sig = (item["role"], tuple(item["features"]), tuple(item["previous_features"]), tuple(item["following_features"]))
        if sig not in signatures:
            old.append(item)
            signatures.add(sig)
            added += 1
    payload = {
        "version": 1,
        "dataset_type": "synthetic_bootstrap_plus_user_corrections",
        "examples": old[-500:],
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = {}
    for item in payload["examples"]:
        counts[item.get("role", "unknown")] = counts.get(item.get("role", "unknown"), 0) + 1
    print("تم إنشاء مكتبة التصحيحات:", target)
    print("أمثلة جديدة:", added, "| إجمالي الأمثلة:", len(payload["examples"]))
    print("توزيع الفئات:", json.dumps(counts, ensure_ascii=False))

if __name__ == "__main__":
    main()
