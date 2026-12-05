# Arabic Document Structure Engine

This module adds a conservative paragraph-role layer to the existing DOCX document intelligence.

## Use
    from docx import Document
    from arabic_document_structure import classify_paragraphs
    doc = Document("input.docx")
    analysis = classify_paragraphs(doc.paragraphs)
    print(analysis["role_counts"])

Roles include title candidates, headings, paragraphs, numbered and bulleted items,
captions, date, reference number, salutation, subject, recipient/sender,
signature, closing, and label/value fields.

## Safety
- Analysis only; source text is returned unchanged.
- Does not create, delete, split, merge, reorder, or rewrite paragraphs.
- Low-confidence guesses are marked for review.
- correction_record() stores measurable features and the corrected role only;
  it deliberately does not store paragraph text.

## Tests
    python -m unittest discover -s tests -v

The rule engine is a baseline, not a trained language model. Validate it against
real, anonymized, institution-approved documents before enabling automatic styling.
