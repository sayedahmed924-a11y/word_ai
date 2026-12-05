"""Local DOCX -> AI-teacher review -> human approval -> student feedback workflow.

Review JSON is written only to the user's chosen local path and contains short
text previews to make human review possible. The persistent training feedback
continues to store hashed features only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document

from teacher_student_training import propose_teacher_labels, approve_teacher_labels


def extract_docx_paragraphs(path: str | Path) -> list[str]:
    """Extract top-level paragraphs in Word document order; table cells are excluded."""
    from docx.oxml.ns import qn
    document = Document(str(path))
    values = []
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            from docx.text.paragraph import Paragraph
            values.append(Paragraph(child, document).text)
    return values


def create_review(source: str | Path, output: str | Path, *,
                  min_confidence: float = 0.88) -> dict:
    source, output = Path(source), Path(output)
    if source.suffix.lower() != ".docx" or not source.is_file():
        raise ValueError("اختر ملف Word بصيغة DOCX موجودًا.")
    paragraphs = extract_docx_paragraphs(source)
    report = propose_teacher_labels(paragraphs, min_confidence=min_confidence)
    by_index = {item["index"]: item for item in report["proposals"]}
    review_items = []
    for index, text in enumerate(paragraphs):
        proposal = by_index.get(index)
        if not proposal:
            continue
        review_items.append({
            "proposal_id": proposal["proposal_id"],
            "paragraph_index": index,
            "preview": text[:240],
            "suggested_role": proposal["role"],
            "confidence": proposal["confidence"],
            "evidence": proposal["evidence"],
        })
    payload = {
        "format": "word-ai-teacher-review-v1",
        "source_name": source.name,
        "paragraph_count": len(paragraphs),
        "proposed_count": len(review_items),
        "rejected_or_uncertain_count": report["rejected_or_uncertain_count"],
        "min_confidence": min_confidence,
        "review_required": True,
        "items": review_items,
        "note": "ملف المراجعة محلي وقد يحتوي مقتطفات من المستند؛ لا تشاركه إذا كان يحتوي بيانات شخصية.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "review_file": str(output),
        "paragraph_count": len(paragraphs),
        "proposed_count": len(review_items),
        "rejected_or_uncertain_count": report["rejected_or_uncertain_count"],
        "automatic_training": False,
    }


def approve_review(source: str | Path, review_file: str | Path,
                   approved_ids: list[str], *, feedback_path: str | Path | None = None) -> dict:
    paragraphs = extract_docx_paragraphs(source)
    review = json.loads(Path(review_file).read_text(encoding="utf-8"))
    if review.get("format") != "word-ai-teacher-review-v1":
        raise ValueError("ملف المراجعة غير معروف أو غير صالح.")
    # Recompute proposals from the current DOCX. Never trust editable labels or
    # IDs supplied by the review JSON itself.
    result = approve_teacher_labels(
        paragraphs, approved_ids, feedback_path=feedback_path,
        min_confidence=max(0.88, float(review.get("min_confidence", 0.88))),
    )
    result["source_name"] = Path(source).name
    result["reviewed_file"] = str(review_file)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="مراجعة ملفات Word لتدريب متعلم Word AI")
    sub = parser.add_subparsers(dest="command", required=True)
    review = sub.add_parser("review", help="إنشاء ملف مقترحات للمراجعة البشرية")
    review.add_argument("--docx", required=True)
    review.add_argument("--output", default="word_ai_review.json")
    review.add_argument("--min-confidence", type=float, default=0.88)
    approve = sub.add_parser("approve", help="اعتماد معرفات المقترحات التي راجعتها")
    approve.add_argument("--docx", required=True)
    approve.add_argument("--review", required=True)
    approve.add_argument("--ids", required=True, help="معرفات المقترحات مفصولة بفواصل")
    approve.add_argument("--feedback", default=None)
    args = parser.parse_args()

    if args.command == "review":
        result = create_review(args.docx, args.output, min_confidence=args.min_confidence)
    else:
        result = approve_review(
            args.docx, args.review,
            [value.strip() for value in args.ids.split(",") if value.strip()],
            feedback_path=args.feedback,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
