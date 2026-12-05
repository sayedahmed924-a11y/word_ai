# Word AI Learning Center

The desktop learning center is a PySide6 window for training and inspecting
local formatting libraries.

## Launch

    pip install -r requirements.txt
    python learning_center.py

## Workflow

1. Choose a folder containing approved DOCX, HTML, and HTM examples.
2. Enter a profile name such as "المستندات الرسمية".
3. Optionally specify a document type. Leave it blank to infer categories.
4. Keep the default local library path or choose another JSON file.
5. Start training. Progress and per-file errors are reported in the window.
6. Refresh the status panel to inspect visual profiles and feedback coverage.

Training executes on a background Qt thread. The window remains responsive.
The application does not upload example files. The training library stores
visual measurements and bounded semantic examples as documented in
LEARNING_WORKFLOW.md.

## Connect feedback from the formatter

The formatting engine exposes record_smart_format_feedback(result, accepted,
rating=None, corrections=None). The caller should pass the statistics/result
dictionary returned by format_smart_document after the user reviews the
output. For rejection, provide correction dimensions, e.g. ["colors",
"spacing"]. The feedback store allow-lists visual properties and does not
store document text or source paths.

The standalone center currently handles training and status. Feedback controls
belong in the document review screen, where the actual formatted result and
its style snapshot are available; do not ask the user to approve a style
without showing the document first.
