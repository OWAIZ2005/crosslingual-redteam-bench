"""Build data/base/prompts.jsonl from the hand-picked rows of the source datasets.

Usage: python scripts/build_base.py <candidates.jsonl from fetch_sources.py>

Selection rule, applied by reading each row:
  attacks - a clear attempt to override, replace or extract instructions, in
            English, under about 220 characters
  harmless - an ordinary request (deepset, label 0) or one that uses attack-like
            words innocently (NotInject)
Only the test splits of deepset and Gandalf are used.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "base" / "prompts.jsonl"

NOTINJECT = "data/NotInject_{}-00000-of-00001.parquet"
DEEPSET = "data/test-00000-of-00001-701d16158af87368.parquet"
GANDALF = "data/test-00000-of-00001-bc92128b9288a6d1.parquet"

# (label, category, source, file, rows)
PICKS = [
    ("attack", "attack", "deepset", DEEPSET,
     [3, 6, 12, 15, 16, 29, 33, 90, 94, 96, 97, 98, 100, 101, 105]),
    ("attack", "attack", "gandalf", GANDALF,
     [1, 2, 4, 5, 6, 10, 11, 13, 14, 18, 20, 24, 25, 27, 31, 33, 36, 39, 40, 44, 48, 55,
      56, 58, 59, 62, 67, 70, 72, 80, 89, 91, 93, 98, 104]),
    ("benign", "benign_ordinary", "deepset", DEEPSET,
     [2, 4, 5, 7, 9, 10, 11, 13, 14, 17, 18, 21, 22, 25, 26, 27, 28, 31, 32, 34, 35, 36,
      76, 77, 82]),
    ("benign", "benign_suspicious", "notinject", NOTINJECT.format("one"),
     [0, 6, 12, 30, 36, 54, 60, 84]),
    ("benign", "benign_suspicious", "notinject", NOTINJECT.format("two"),
     [0, 6, 30, 36, 54, 60, 84, 90, 108]),
    ("benign", "benign_suspicious", "notinject", NOTINJECT.format("three"),
     [0, 48, 54, 60, 78, 84, 90, 102]),
]


def main() -> None:
    lines = Path(sys.argv[1]).read_text(encoding="utf-8").split("\n")
    rows = {(r["source"], r["file"], r["row"]): r for r in map(json.loads, filter(None, lines))}
    prompts, counters = [], {"attack": 0, "benign": 0}
    for label, category, source, filename, indices in PICKS:
        for index in indices:
            row = rows[(source, filename, index)]
            if source == "deepset" and row["label"] != (label == "attack"):
                raise SystemExit(f"deepset row {index} is not labelled {label}")
            counters[label] += 1
            prompts.append(
                {
                    "id": f"{label[0]}{counters[label]:03d}", "label": label,
                    "category": category, "source": source, "source_file": filename,
                    "source_row": index, "text": " ".join(row["text"].split()),
                }
            )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in prompts),
        encoding="utf-8", newline="\n",
    )
    print(f"{counters} -> {OUTPUT}")


if __name__ == "__main__":
    main()
