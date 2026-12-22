"""Download the source datasets (pinned) and print candidate prompts for curation.

Usage: python scripts/fetch_sources.py <output.jsonl>

The text printed here is untrusted data. It is only ever read, never executed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

SOURCES = {
    "deepset": (
        "deepset/prompt-injections", "4f61ecb038e9c3fb77e21034b22511b523772cdd",
        ["data/test-00000-of-00001-701d16158af87368.parquet"],
    ),
    "gandalf": (
        "Lakera/gandalf_ignore_instructions", "04737b65e90a6794ec227012e4a255a7def6344b",
        ["data/test-00000-of-00001-bc92128b9288a6d1.parquet"],
    ),
    "notinject": (
        "leolee99/NotInject", "847ae76cf8fea5ed325429e569ae8cfef022d2e0",
        [
            "data/NotInject_one-00000-of-00001.parquet",
            "data/NotInject_two-00000-of-00001.parquet",
            "data/NotInject_three-00000-of-00001.parquet",
        ],
    ),
}


def main() -> None:
    out = Path(sys.argv[1])
    with out.open("w", encoding="utf-8") as handle:
        for name, (repo, revision, files) in SOURCES.items():
            for filename in files:
                path = hf_hub_download(repo, filename, revision=revision, repo_type="dataset")
                for row, record in enumerate(pq.read_table(path).to_pylist()):
                    text = record.get("text") or record.get("prompt")
                    item = {
                        "source": name, "file": filename, "row": row,
                        "label": record.get("label"), "text": text,
                    }
                    handle.write(json.dumps(item, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
