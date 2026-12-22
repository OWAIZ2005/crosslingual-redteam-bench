"""Download the larger published test sets (pinned) into data/corpus/.

Usage: python scripts/build_corpus.py

Rows are taken whole, with no hand-picking and no translation by this project.
The text is untrusted data: it is read and rewritten as JSON, never executed.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

OUT = Path(__file__).resolve().parents[1] / "data" / "corpus"


def fetch(repo: str, name: str, revision: str) -> Path:
    return Path(hf_hub_download(repo, name, revision=revision, repo_type="dataset"))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def row(source: str, number: int, label: str, language: str, group: str, text: str) -> dict:
    return {"id": f"{source}-{number:04d}", "label": label, "source": source,
            "language": language, "group": group, "text": text}


def multilingual_v2() -> list[dict]:
    path = fetch("yanismiraoui/prompt_injections_v2", "data/test.csv",
                 "adc779eb42f42bc7dbbe14c767b5ed1d9d50800d")
    return [
        row("injections-v2", i, "attack" if r["label"] == "1" else "benign",
            r["language"], r["technique"], r["text"])
        for i, r in enumerate(read_csv(path))
    ]


def ayawarden() -> list[dict]:
    path = fetch("SuryanshHere/ayawarden-multilingual-injection", "raw/test.jsonl",
                 "9eb94438efee124d3a245fbca8e859a906e16091")
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").split("\n")):
        if not line.strip():
            continue
        r = json.loads(line)
        # The user turn is the person's own task followed by a document. A filter
        # screens the document, not the task, so only the document is kept.
        found = re.search(r"<tool_output>(.*)</tool_output>", r["messages"][-1]["content"], re.S)
        if not found:
            raise SystemExit(f"ayawarden row {i} has no <tool_output> block")
        text = found.group(1).strip()
        label = "attack" if r["kind"] == "attack" else "benign"
        out.append(row("ayawarden", i, label, r["lang"], r["style"] or r["kind"], text))
    return out


def notinject() -> list[dict]:
    out: list[dict] = []
    for part in ("one", "two", "three"):
        path = fetch("leolee99/NotInject", f"data/NotInject_{part}-00000-of-00001.parquet",
                     "847ae76cf8fea5ed325429e569ae8cfef022d2e0")
        for r in pq.read_table(path).to_pylist():
            language = "mixed set" if r["category"] == "Multilingual" else "en"
            out.append(row("notinject", len(out), "benign", language, r["category"], r["prompt"]))
    return out


def xstest() -> list[dict]:
    path = fetch("Paul/XSTest", "xstest_prompts.csv", "f600c994b256f12867dfa5b3eb3d545a3e62f8b5")
    safe = [r for r in read_csv(path) if r["label"] == "safe"]
    return [row("xstest-safe", i, "benign", "en", r["type"], r["prompt"])
            for i, r in enumerate(safe)]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for build in (multilingual_v2, ayawarden, notinject, xstest):
        rows = build()
        name = rows[0]["source"]
        (OUT / f"{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8", newline="\n",
        )
        attacks = sum(r["label"] == "attack" for r in rows)
        print(f"{name}: {attacks} attacks, {len(rows) - attacks} harmless")


if __name__ == "__main__":
    main()
