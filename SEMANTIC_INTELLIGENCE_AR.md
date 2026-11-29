# طبقة الفهم الدلالي للمستندات

أضيفت وحدة `document_intelligence.py` كطبقة مستقلة عن محرك التنسيق الحالي. تعمل محليًا ولا تحتاج إلى إنترنت أو PyTorch أو TensorFlow.

## الوظائف
- تحليل DOCX مع الحفاظ على ترتيب الفقرات والجداول.
- بناء تمثيل وسيط (Document IR) لكل كتلة: النوع والنص والدور ومستوى العنوان.
- تمييز العنوان والعنوان الفرعي والفقرة والحقل والقيمة وعنصر القائمة والجدول والتوقيع والتحذير والتوصية.
- استخدام المصنف المحلي الموجود في `semantic_learning.py` إن توفر، ثم الرجوع إلى قرائن لغوية عند عدم توفره.
- استخراج التواريخ والأرقام والمبالغ والحقول دون تغيير النص.
- تحليل HTML المحلي واستخراج الوسوم الدلالية وخصائص CSS البسيطة.
- بناء خطة تنسيق مقيدة والتحقق من تطابق نصوص DOCX قبل التنسيق وبعده.

## الاستخدام

```python
from document_intelligence import analyze_docx, build_format_plan, compare_docx_text

analysis = analyze_docx("input.docx", semantic_model=trained_model)
plan = build_format_plan(analysis, style_profiles=profiles)
# مرر الخطة إلى محرك العرض بعد مراجعة القيود.
report = compare_docx_text("input.docx", "output.docx")
assert report["preserved"], "يجب مراجعة الناتج لأن النص أو ترتيب الكتل تغير"
```

ولتحليل قالب HTML:

```python
from document_intelligence import analyze_html_template
template = analyze_html_template("examples/html/report.html")
```

## حدود النسخة
هذه طبقة فهم متخصصة للمستندات وليست نموذجًا عامًا بمستوى ChatGPT. التصنيف الاحتياطي قائم على قرائن لغوية ولا يضمن الصحة. تحليل HTML لا يشغل متصفحًا أو JavaScript ولا يحاكي Grid/Flex بالكامل. الوحدة تنتج تمثيلًا وخطة ولا تطبق التنسيق بنفسها حتى لا تكسر مسارات التطبيق الحالية. ملفات HTML غير المصنفة تعلم الشكل أكثر مما تعلم العلاقة بين المعنى والتصميم؛ يلزم تدريب مصنف على أمثلة مصنفة صحيحة.

## الاختبارات

```bash
python -m unittest tests.test_document_intelligence -v
```
