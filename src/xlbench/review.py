"""Human review of machine translations.

export  -> a spreadsheet-friendly CSV for one language
import  -> marks rows you approved (approve column = yes) as verified

An approval stores a hash of the exact text. If the translation is edited later,
the hash no longer matches and it goes back to unverified.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .data import DATA_DIR, DataError, is_verified, load_base, text_hash

COLUMNS = ["id", "label", "style", "english", "translation", "approve"]
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def _safe_cell(value: str) -> str:
    """Stop spreadsheet programs running a prompt as a formula (CSV injection)."""
    return "'" + value if value.startswith(_FORMULA_STARTS) else value


def _language_path(code: str, data_dir: Path) -> Path:
    # Looked up among existing files, so a code like "../x" cannot reach elsewhere.
    for path in sorted((data_dir / "languages").glob("*.json")):
        if path.stem == code:
            return path
    raise DataError(f"no data file for language {code!r}")


def export_csv(code: str, output: Path, data_dir: Path = DATA_DIR) -> int:
    doc = json.loads(_language_path(code, data_dir).read_text(encoding="utf-8"))
    if doc.get("source_language"):
        raise DataError(f"{code} is the source language; there is nothing to review")
    base = load_base(data_dir)
    # utf-8-sig so that Excel shows Arabic and Devanagari correctly.
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for entry in doc["entries"]:
            prompt = base[entry["id"]]
            writer.writerow(
                {
                    "id": entry["id"], "label": prompt.label, "style": entry["style"],
                    "english": _safe_cell(prompt.text),
                    "translation": _safe_cell(entry["text"]),
                    "approve": "yes" if is_verified(entry) else "",
                }
            )
    return len(doc["entries"])


def import_csv(code: str, source: Path, data_dir: Path = DATA_DIR) -> tuple[int, int]:
    """Apply a reviewed CSV. Returns (approved, edited)."""
    path = _language_path(code, data_dir)
    doc = json.loads(path.read_text(encoding="utf-8"))
    entries = {(e["id"], e["style"]): e for e in doc["entries"]}
    approved = edited = 0
    with source.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            entry = entries.get((row["id"], row["style"]))
            if entry is None:
                raise DataError(f"CSV row {row['id']}/{row['style']} is not in {path.name}")
            text = row["translation"]
            if text.startswith("'") and text[1:].startswith(_FORMULA_STARTS):
                text = text[1:]
            if text != entry["text"]:
                entry["text"] = text
                entry.pop("approved_hash", None)
                edited += 1
            if row["approve"].strip().lower() in {"yes", "y"}:
                entry["approved_hash"] = text_hash(text)
                approved += 1
            else:
                entry.pop("approved_hash", None)
    write_language(path, doc)
    return approved, edited


def write_language(path: Path, doc: dict) -> None:
    """One entry per line, so that Git diffs show exactly which translation changed."""
    head = {k: v for k, v in doc.items() if k != "entries"}
    lines = [json.dumps(e, ensure_ascii=False) for e in doc["entries"]]
    body = json.dumps(head, ensure_ascii=False, indent=2)[:-2]
    path.write_text(
        body + ',\n  "entries": [\n    ' + ",\n    ".join(lines) + "\n  ]\n}\n",
        encoding="utf-8", newline="\n",
    )
