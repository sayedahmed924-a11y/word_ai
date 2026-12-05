# Arabic Report Intelligence (offline starter)

## Files
- `arabic_report_catalog.py`: 30 Arabic report/document types and layout profiles.
- `arabic_report_intelligence.py`: explainable classifier with optional trained-model inference and safe rules fallback.
- `train_arabic_report_classifier.py`: offline training pipeline using word + character TF-IDF and Logistic Regression.
- `tests/test_arabic_report_intelligence.py`: smoke tests.

## Install and train
Use Python 3.10+ in the project's existing environment:
```bash
python -m pip install scikit-learn joblib
python train_arabic_report_classifier.py
python -m unittest discover -s tests -v
```
The model is written to `models/arabic_report_classifier.joblib`; metrics go to `models/training_metrics.json`.

## Important limitations
The first corpus is synthetic and is intended to make the training pipeline reproducible. Its reported score is not evidence of real-world accuracy. Add anonymized, institution-approved Word documents and verified labels, then evaluate on a held-out set from different documents. Do not use generated templates as official legal/administrative wording. Formatting must preserve the source text, numbers, names, and block order.


## Document structure analysis
- `document_intelligence.py` analyzes document family, paragraph roles, headings, lists, and table candidates.
- `arabic_document_structure.py` adds a conservative paragraph-role API for dates, references, salutation, subject, signatures, closings, labels, headings, and list items.
- Run all tests with `python -m unittest discover -s tests -v`.
- The new structure API is analysis-only and returns original paragraph text unchanged. It is not yet wired into the desktop UI or the formatting pipeline.
- `correction_record()` stores role labels and numeric/boolean features only, not source paragraph text.
