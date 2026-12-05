"""Arabic report catalog: document families, sections, and layout profiles.

This is a starter catalog, not a collection of official/legal templates.
It describes common structures; users must supply approved institutional wording.
"""
from __future__ import annotations

REPORT_CATALOG = {
    "تقرير إداري": {"family":"إداري","sections":["العنوان","الجهة المعدة","التاريخ","الموضوع","مقدمة","الهدف","نطاق التقرير","عرض الأعمال","النتائج","التوصيات","المرفقات","المعد","الاعتماد"],"style":"formal_blue"},
    "تقرير متابعة": {"family":"إداري","sections":["العنوان","الفترة الزمنية","الهدف","الأعمال المخطط لها","ما تم إنجازه","نسبة الإنجاز","المعوقات","الإجراءات التصحيحية","التوصيات"],"style":"progress"},
    "تقرير إنجاز": {"family":"إداري","sections":["الجهة","الفترة","ملخص الإنجاز","الأعمال المنفذة","مؤشرات الأداء","الأثر","التحديات","التوصيات"],"style":"executive"},
    "تقرير يومي": {"family":"إداري","sections":["التاريخ","ملخص اليوم","الأعمال المنفذة","الملاحظات","المشكلات","الإجراءات","أعمال اليوم التالي"],"style":"compact"},
    "تقرير أسبوعي": {"family":"إداري","sections":["الأسبوع","ملخص الأداء","الأعمال المنجزة","الأعمال المتأخرة","المؤشرات","خطة الأسبوع القادم"],"style":"progress"},
    "تقرير شهري": {"family":"إداري","sections":["الشهر","الملخص التنفيذي","الأعمال","المؤشرات الشهرية","المقارنة","المعوقات","التوصيات"],"style":"executive"},
    "تقرير سنوي": {"family":"إداري","sections":["السنة","مقدمة","الأهداف","الإنجازات","الإحصاءات","المقارنة السنوية","التحديات","خطة العام التالي"],"style":"annual"},
    "تقرير حالة طالب": {"family":"تعليمي","sections":["بيانات الطالب","البرنامج الدراسي","السجل الأكاديمي","النتائج","المقررات","الإنذارات","الأعذار","الموقف الحالي","الإفادة الختامية"],"style":"academic"},
    "تقرير نتائج": {"family":"تعليمي","sections":["الفرقة","الفصل الدراسي","إحصاء النجاح والرسوب","التقديرات","المقررات","المقارنة","الملاحظات"],"style":"data"},
    "تقرير غياب": {"family":"تعليمي","sections":["بيانات الطالب","الفترة","أيام الغياب","نسبة الغياب","الأعذار المقدمة","الإجراءات","التوصية"],"style":"academic"},
    "تقرير متابعة أكاديمية": {"family":"تعليمي","sections":["بيانات الطالب","المستوى الدراسي","مؤشرات الأداء","نقاط القوة","جوانب التحسين","خطة المتابعة","التوصيات"],"style":"academic"},
    "تقرير مالي": {"family":"مالي","sections":["الفترة المالية","الملخص","الإيرادات","المصروفات","الأرصدة","الانحرافات","الملاحظات","التوصيات"],"style":"finance"},
    "تقرير مصروفات": {"family":"مالي","sections":["البند","القيمة المعتمدة","القيمة المنصرفة","المتبقي","نسبة الصرف","المستندات المؤيدة"],"style":"finance"},
    "تقرير إيرادات": {"family":"مالي","sections":["مصدر الإيراد","القيمة","تاريخ التحصيل","إجمالي الإيرادات","المتأخرات","الملاحظات"],"style":"finance"},
    "تقرير مراجعة مالية": {"family":"مالي","sections":["نطاق المراجعة","المستندات","نتائج الفحص","الفروق","الملاحظات","الإجراءات المقترحة"],"style":"audit"},
    "تقرير فني": {"family":"فني","sections":["موضوع التقرير","الغرض","المواصفات","منهج الفحص","الملاحظات الفنية","النتائج","التوصيات"],"style":"technical"},
    "تقرير صيانة": {"family":"فني","sections":["الأصل أو الجهاز","بيانات العطل","الفحص","سبب العطل","أعمال الصيانة","قطع الغيار","اختبار التشغيل"],"style":"technical"},
    "تقرير أعطال": {"family":"فني","sections":["وصف العطل","وقت الاكتشاف","نطاق التأثير","السبب المحتمل","الإجراء المتخذ","الحالة","الإجراء الوقائي"],"style":"technical"},
    "تقرير جودة": {"family":"رقابي","sections":["معيار الجودة","نطاق التقييم","أدلة التحقق","حالات عدم المطابقة","الإجراءات التصحيحية","نتيجة المتابعة"],"style":"audit"},
    "تقرير تفتيش": {"family":"رقابي","sections":["جهة التفتيش","مكان وتاريخ الزيارة","نطاق التفتيش","المشاهدات","المخالفات المرصودة","الإجراءات","التوصيات"],"style":"audit"},
    "تقرير بحثي": {"family":"بحثي","sections":["العنوان","الملخص","المقدمة","مشكلة البحث","الأهداف","المنهجية","النتائج","المناقشة","الخاتمة","المراجع"],"style":"research"},
    "تقرير تجربة": {"family":"بحثي","sections":["عنوان التجربة","الهدف","الأدوات","خطوات التنفيذ","البيانات","النتائج","تحليل النتائج","الاستنتاج"],"style":"research"},
    "تقرير مشروع": {"family":"مشروعات","sections":["اسم المشروع","الفترة","نطاق العمل","المراحل","نسبة التقدم","المخاطر","المعوقات","الميزانية","الخطوات القادمة"],"style":"project"},
    "تقرير مخاطر": {"family":"مشروعات","sections":["الخطر","احتمالية الحدوث","الأثر","درجة الخطورة","إجراءات التخفيف","المسؤول","حالة المعالجة"],"style":"risk"},
    "محضر اجتماع": {"family":"إجرائي","sections":["بيانات الاجتماع","التاريخ والوقت","الحضور","جدول الأعمال","المناقشات","القرارات","المسؤوليات","موعد الاجتماع القادم"],"style":"minutes"},
    "تقرير واقعة": {"family":"إجرائي","sections":["بيانات الواقعة","التاريخ والمكان","الأطراف","وصف الواقعة","الإجراءات المتخذة","المستندات","ما يلزم عرضه"],"style":"formal_blue"},
    "تقرير إحصائي": {"family":"إحصائي","sections":["موضوع الإحصاء","مصدر البيانات","الفترة","المنهج","الجداول","المؤشرات","المقارنات","الاستنتاجات"],"style":"data"},
    "تقرير مؤشرات أداء": {"family":"إحصائي","sections":["المؤشر","المستهدف","القيمة الفعلية","نسبة التحقيق","الاتجاه","مصدر القياس","الإجراء المقترح"],"style":"executive"},
    "خطاب رسمي": {"family":"مراسلات","sections":["الجهة المرسل إليها","التحية","الموضوع","نص الخطاب","المرفقات","الخاتمة","اسم وصفة المرسل","التوقيع"],"style":"official_letter"},
    "مذكرة داخلية": {"family":"مراسلات","sections":["إلى","من","التاريخ","الموضوع","العرض","الرأي أو التوصية","التوقيع"],"style":"memo"},
}

STYLE_PROFILES = {
    "formal_blue":{"title_size":18,"body_size":13,"heading_size":15,"accent":"1F4E78","font":"Arial","rtl":True},
    "progress":{"title_size":18,"body_size":12,"heading_size":14,"accent":"287C72","font":"Arial","rtl":True},
    "executive":{"title_size":20,"body_size":12,"heading_size":15,"accent":"243B53","font":"Arial","rtl":True},
    "compact":{"title_size":16,"body_size":11,"heading_size":13,"accent":"365F91","font":"Arial","rtl":True},
    "annual":{"title_size":20,"body_size":13,"heading_size":16,"accent":"375623","font":"Arial","rtl":True},
    "academic":{"title_size":18,"body_size":13,"heading_size":15,"accent":"1F4E78","font":"Arial","rtl":True},
    "data":{"title_size":17,"body_size":11,"heading_size":13,"accent":"4472C4","font":"Arial","rtl":True},
    "finance":{"title_size":18,"body_size":11,"heading_size":14,"accent":"548235","font":"Arial","rtl":True},
    "audit":{"title_size":18,"body_size":12,"heading_size":14,"accent":"7F6000","font":"Arial","rtl":True},
    "technical":{"title_size":18,"body_size":12,"heading_size":14,"accent":"305496","font":"Arial","rtl":True},
    "research":{"title_size":18,"body_size":13,"heading_size":15,"accent":"203864","font":"Arial","rtl":True},
    "project":{"title_size":18,"body_size":12,"heading_size":14,"accent":"5B9BD5","font":"Arial","rtl":True},
    "risk":{"title_size":18,"body_size":12,"heading_size":14,"accent":"C00000","font":"Arial","rtl":True},
    "minutes":{"title_size":17,"body_size":12,"heading_size":14,"accent":"404040","font":"Arial","rtl":True},
    "official_letter":{"title_size":16,"body_size":14,"heading_size":14,"accent":"1F1F1F","font":"Arial","rtl":True},
    "memo":{"title_size":16,"body_size":13,"heading_size":14,"accent":"44546A","font":"Arial","rtl":True},
}

def get_report_profile(report_type: str) -> dict:
    item = REPORT_CATALOG.get(report_type)
    if not item:
        return {"report_type": report_type, "known": False, "sections": [], "style": STYLE_PROFILES["formal_blue"]}
    return {"report_type": report_type, "known": True, **item, "style": STYLE_PROFILES[item["style"]]}
