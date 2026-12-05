"""Unified offline workflow for learning Word/HTML styles and user corrections."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

SUPPORTED_EXTENSIONS = {".docx", ".html", ".htm"}
DEFAULT_MAX_FILES = 1000

def discover_training_examples(folder, recursive=True, max_files=DEFAULT_MAX_FILES):
    """Find supported example files deterministically, without opening them."""
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError("مجلد النماذج غير موجود: " + str(root))
    if type(max_files) is not int or not 1 <= max_files <= 10000:
        raise ValueError("الحد الأقصى للملفات يجب أن يكون بين 1 و10000.")
    iterator = root.rglob("*") if recursive else root.iterdir()
    found = []
    for path in iterator:
        try:
            if not path.is_file() or path.is_symlink():
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if path.name.startswith("~$") or path.name.startswith("."):
                continue
            found.append(path)
        except OSError:
            continue
    found.sort(key=lambda item: (item.name.casefold(), str(item).casefold()))
    if len(found) > max_files:
        raise ValueError(
            f"عدد النماذج {len(found)} يتجاوز الحد الآمن {max_files}. "
            "قسّم المكتبة إلى مجلدات أصغر."
        )
    return found

def train_from_folder(folder, profile_name, library_path=None,
                      document_type=None, recursive=True,
                      max_files=DEFAULT_MAX_FILES, progress_callback=None):
    """Extract styles from real DOCX/HTML examples and update a named profile."""
    paths = discover_training_examples(folder, recursive, max_files)
    if not paths:
        raise ValueError("لم يتم العثور على ملفات DOCX أو HTML صالحة في المجلد.")
    from style_learning import train_style_profile
    profile = train_style_profile(
        paths, profile_name, library_path=library_path,
        document_type=document_type, progress_callback=progress_callback,
    )
    report = dict(profile.get("training_report", {}))
    report["input_folder"] = str(Path(folder).expanduser().resolve())
    report["profile_name"] = profile_name
    report["sample_count"] = profile.get("sample_count", len(paths))
    report["training_method"] = profile.get("training_method", "unknown")
    report["neural_training"] = profile.get("neural_training", {"available": False})
    report["semantic_training"] = profile.get("semantic_training", {"available": False})
    return {"profile": profile, "report": report}

def record_user_review(profile_name, accepted, profile_snapshot,
                       corrections=None, rating=None, feedback_path=None,
                       rtl=True):
    """Record explicit user approval/rejection using only allow-listed style data."""
    from feedback_learning import build_style_snapshot, record_format_feedback
    snapshot = profile_snapshot
    if isinstance(profile_snapshot, dict) and "typography" not in profile_snapshot:
        snapshot = build_style_snapshot(profile_snapshot, rtl=rtl)
    return record_format_feedback(
        profile_name=profile_name, accepted=accepted, rating=rating,
        corrections=corrections, style_snapshot=snapshot,
        feedback_path=feedback_path,
    )

def get_learning_status(library_path=None, feedback_path=None):
    """Return concise library and correction-learning status."""
    from style_learning import load_style_library
    from feedback_learning import get_dimension_learning_summary
    library = load_style_library(library_path)
    profiles = []
    for name, item in sorted(library.items()):
        profiles.append({
            "name": name, "sample_count": int(item.get("sample_count", 0) or 0),
            "source_types": item.get("source_types", {}),
            "document_types": item.get("document_types", {}),
            "training_method": item.get("training_method", "unknown"),
            "neural_training": item.get("neural_training", {"available": False}),
            "semantic_training": item.get("semantic_training", {"available": False}),
        })
    return {
        "profile_count": len(profiles), "profiles": profiles,
        "feedback_dimensions": get_dimension_learning_summary(feedback_path),
    }

def main(argv=None):
    parser = argparse.ArgumentParser(description="Word AI offline style learning")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="Train a style profile from DOCX/HTML files")
    train.add_argument("folder")
    train.add_argument("profile_name")
    train.add_argument("--library")
    train.add_argument("--document-type")
    train.add_argument("--non-recursive", action="store_true")
    train.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    status = sub.add_parser("status", help="Show learned profiles and feedback coverage")
    status.add_argument("--library")
    status.add_argument("--feedback")
    args = parser.parse_args(argv)
    if args.command == "train":
        result = train_from_folder(
            args.folder, args.profile_name, args.library, args.document_type,
            recursive=not args.non_recursive, max_files=args.max_files,
        )
    else:
        result = get_learning_status(args.library, args.feedback)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

if __name__ == "__main__":
    main()
