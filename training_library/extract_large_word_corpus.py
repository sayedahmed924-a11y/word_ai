"""Extract a balanced, privacy-preserving sample from a large generated DOCX corpus."""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract_word_role_training import extract

ROLES = (
    "title", "heading", "paragraph", "bullet_item", "numbered_item",
    "list_item", "implicit_list_item", "table_candidate",
    "table_row_candidate", "caption", "quote",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-per-role", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=73)
    args = parser.parse_args()

    if args.max_per_role < 1:
        raise SystemExit("--max-per-role يجب أن يكون أكبر من صفر")

    root = Path(args.input_dir)
    files = sorted(root.rglob("*.docx"))
    if not files:
        raise SystemExit("لم يتم العثور على ملفات DOCX")

    rng = random.Random(args.seed)
    reservoirs = {role: [] for role in ROLES}
    counts = Counter()

    for index, path in enumerate(files, 1):
        for item in extract(path):
            role = item.get("role")
            if role not in reservoirs:
                continue

            counts[role] += 1
            bucket = reservoirs[role]
            if len(bucket) < args.max_per_role:
                bucket.append(item)
            else:
                replacement_index = rng.randrange(counts[role])
                if replacement_index < args.max_per_role:
                    bucket[replacement_index] = item

        if index % 5000 == 0:
            print(f"Scanned {index}/{len(files)} DOCX", flush=True)

    examples = [item for role in ROLES for item in reservoirs[role]]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 2,
        "dataset_type": "synthetic_100k_docx_role_training",
        "source_documents": len(files),
        "role_examples_seen": dict(counts),
        "examples_per_role": {role: len(reservoirs[role]) for role in ROLES},
        "examples": examples,
    }
    output.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )

    print("DOCX scanned:", len(files))
    print("Role examples sampled:", len(examples))
    print(
        "Per-role:",
        json.dumps(payload["examples_per_role"], ensure_ascii=False),
    )


if __name__ == "__main__":
    main()
