"""Command-line entry point for the offline Word AI hybrid engine."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from hybrid_engine import engine_status, format_document, train_from_examples


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Arabic Word AI Hybrid - offline DOCX formatting and local learning"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show available local engines")

    train = sub.add_parser("train", help="Train a local style profile from DOCX/HTML examples")
    train.add_argument("--name", required=True, help="Profile name")
    train.add_argument("--type", default=None, help="Optional document category label")
    train.add_argument("--library", default=None, help="Optional style_library.json path")
    train.add_argument("examples", nargs="+", help="Local DOCX/HTML/HTM example paths")

    fmt = sub.add_parser("format", help="Format a DOCX without overwriting the source")
    fmt.add_argument("source")
    fmt.add_argument("destination")
    fmt.add_argument("--profile", default="auto")
    fmt.add_argument("--ltr", action="store_true", help="Disable right-to-left paragraph layout")
    fmt.add_argument("--no-tables", action="store_true", help="Do not style existing tables")

    args = parser.parse_args(argv)
    if args.command == "status":
        print(json.dumps(engine_status(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "train":
        result = train_from_examples(
            args.examples, args.name, document_type=args.type, library_path=args.library
        )
    else:
        result = format_document(
            args.source,
            args.destination,
            style_profile=args.profile,
            rtl=not args.ltr,
            format_tables=not args.no_tables,
            convert_to_tables=False,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
