# Unified offline learning workflow

This workflow connects the existing DOCX/HTML style extractor, profile trainer,
and privacy-conscious user feedback store.

## Train from a folder

    python learning_workflow.py train "D:\WordAI\training_examples" "Arabic Office"

Supported files: .docx, .html, .htm. Folders are scanned recursively by
default. The default limit is 1,000 files per training run to keep memory use
bounded on modest computers.

Optional arguments:

    --document-type "تقرير إداري"
    --library "D:\WordAI\style_library.json"
    --non-recursive
    --max-files 250

Training adds new samples to an existing profile with the same name; it does
not silently replace its history.

## Review feedback

Call record_user_review() after the user accepts or rejects a generated style.
Pass a style profile snapshot and optional correction categories such as
colors, typography, spacing, tables, rtl, or layout.

    from learning_workflow import record_user_review
    record_user_review("Arabic Office", True, selected_profile, rating=5, rtl=True)

For a rejection, provide targeted correction categories:

    record_user_review("Arabic Office", False, selected_profile,
                       corrections=["colors", "spacing"], rtl=True)

Only allow-listed visual properties and aggregate decisions are saved. The
source document, student names, paragraphs, and file contents are not stored
in the feedback file.

## Status

    python learning_workflow.py status

This reports available learned profiles and the dimensions with enough
positive examples and explicit corrections to personalize formatting.

## Important limits

- Word/HTML examples teach visual style and document structure, not universal
  language understanding.
- The semantic classifier uses labels and training text extracted by the
  existing pipeline. Its measured quality depends on the real examples.
- Neural training may be unavailable if optional runtime dependencies are not
  installed; the statistical style profile remains available.
- A profile should be validated on separate documents before being trusted.
