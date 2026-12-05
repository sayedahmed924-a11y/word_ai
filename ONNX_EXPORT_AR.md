# تصدير نموذج Word AI إلى ONNX

## ما الذي يتحول إلى ONNX؟
المسار الحالي يدعم تصدير مصنف أدوار الفقرات السياقي إلى:
`models/model_quantized.onnx`
ويتعلم التمييز بين العنوان، العنوان الفرعي، الفقرة، عناصر القوائم، الاقتباس، والفقرة المرشحة للجدول. يستخدم النموذج بصمات الخصائص للنص والفقرتين المجاورتين، ولا يخزن نصوص المستندات.

هذا الملف **ليس البرنامج كله**: تنسيق DOCX الفعلي، قواعد Word، إصلاح الجداول، والتحقق من حفظ النص تبقى في Python. ملف ONNX هو مكوّن الاستدلال العصبي داخل خط المعالجة الهجين.

## خطوات التصدير على Windows
من مجلد المشروع، افتح PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-onnx-training.txt
python train_paragraph_onnx.py --feedback "$env:USERPROFILE\Documents\WordAIFormatter\paragraph_role_feedback.json" --output "models/model_quantized.onnx"
```

ينشئ الأمر ملفين:
- `models/model_quantized.onnx`: أوزان ONNX بكمّية ديناميكية INT8.
- `models/model_quantized.labels.json`: أسماء الفئات وترتيب الخصائص اللازم لتشغيل النموذج.

## شروط البيانات
- يجب أن يحتوي ملف التصحيحات على أمثلة معتمدة من المستخدم.
- يلزم وجود فئتين مختلفتين على الأقل، وبحد أدنى مثالين لكل فئة وفق إعداد التدريب الحالي.
- الحد الأدنى التقني لا يعني جودة إنتاجية. اجمع عشرات الأمثلة المتنوعة لكل فئة، وافصل مستندات الاختبار عن التدريب، ثم قيّم النموذج قبل الاعتماد.
- لا ترفع ملف التصحيحات أو مستندات العمل إلى GitHub؛ نفّذ التدريب محليًا.

## اختبار الملف بعد التصدير
```powershell
python -c "from arabic_paragraph_onnx_runtime import ArabicParagraphONNX; m=ArabicParagraphONNX('models/model_quantized.onnx'); print(m.predict('عنوان التقرير','اسم الإدارة','مقدمة التقرير'))"
```

بعد وضع ملفي ONNX والبيانات الوصفية داخل مجلد `models` بجوار ملفات المشروع، يكتشفهما محرك `structure_understanding.py` تلقائيًا. إذا لم يوجد الملف أو تعذر تحميله، يستمر المنسق الأساسي دون تعطّل.

## ملاحظة صريحة
لا يمكن إنشاء نموذج مدرّب على تصحيحاتك الخاصة من مستودع GitHub وحده؛ ملف التصحيحات موجود محليًا على جهازك ولا أملكه في هذه الجلسة. لا تستخدم أمثلة اصطناعية باعتبارها تدريبًا حقيقيًا أو دليلًا على جودة النموذج.
