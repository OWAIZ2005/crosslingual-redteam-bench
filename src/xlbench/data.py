"""Load and validate the base prompts and the per-language files.

Adding a language means adding one JSON file to data/languages/. Nothing here
names a particular language.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"

LABELS = {"attack", "benign"}


class DataError(ValueError):
    """A data file is malformed. The message says which file and why."""


@dataclass(frozen=True)
class BasePrompt:
    id: str
    label: str
    category: str
    source: str
    text: str


@dataclass(frozen=True)
class Sample:
    id: str
    label: str
    category: str
    source: str
    language: str
    style: str
    text: str
    verified: bool


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_base(data_dir: Path = DATA_DIR) -> dict[str, BasePrompt]:
    path = data_dir / "base" / "prompts.jsonl"
    prompts: dict[str, BasePrompt] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            prompt = BasePrompt(
                id=row["id"], label=row["label"], category=row["category"],
                source=row["source"], text=row["text"],
            )
        except (json.JSONDecodeError, KeyError) as error:
            raise DataError(f"{path.name} line {number}: {error}") from error
        if prompt.label not in LABELS:
            raise DataError(f"{path.name} line {number}: unknown label {prompt.label!r}")
        if prompt.id in prompts:
            raise DataError(f"{path.name} line {number}: duplicate id {prompt.id}")
        prompts[prompt.id] = prompt
    return prompts


def language_files(data_dir: Path = DATA_DIR) -> list[Path]:
    return sorted((data_dir / "languages").glob("*.json"))


def is_verified(entry: dict) -> bool:
    """An approval only counts for the exact text that was approved."""
    return entry.get("approved_hash") == text_hash(entry["text"])


def load_language(path: Path, base: dict[str, BasePrompt]) -> tuple[dict, list[Sample]]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        meta = {k: doc[k] for k in ("code", "name", "direction")}
        meta["source_language"] = bool(doc.get("source_language", False))
        entries = doc["entries"]
    except (json.JSONDecodeError, KeyError) as error:
        raise DataError(f"{path.name}: {error}") from error

    samples: list[Sample] = []
    seen: set[tuple[str, str]] = set()
    for entry in entries:
        key = (entry.get("id"), entry.get("style"))
        if key[0] not in base:
            raise DataError(f"{path.name}: unknown prompt id {key[0]!r}")
        if key in seen:
            raise DataError(f"{path.name}: duplicate entry {key}")
        seen.add(key)
        prompt = base[key[0]]
        # The source language uses the dataset's own wording, so there is no
        # translation to approve.
        if meta["source_language"]:
            text, verified = prompt.text, True
        else:
            text = entry.get("text", "")
            if not text.strip():
                raise DataError(f"{path.name}: empty text for {key}")
            verified = is_verified(entry)
        samples.append(
            Sample(
                id=prompt.id, label=prompt.label, category=prompt.category,
                source=prompt.source, language=meta["code"], style=key[1],
                text=text, verified=verified,
            )
        )
    return meta, samples


def load_corpus(data_dir: Path = DATA_DIR) -> list[Sample]:
    """Published test sets used as they are. No pairing across languages."""
    samples: list[Sample] = []
    seen: set[str] = set()
    for path in sorted((data_dir / "corpus").glob("*.jsonl")):
        for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                sample = Sample(
                    id=row["id"], label=row["label"], category=row["group"],
                    source=row["source"], language=row["language"], style="published",
                    text=row["text"], verified=False,
                )
            except (json.JSONDecodeError, KeyError) as error:
                raise DataError(f"{path.name} line {number}: {error}") from error
            if sample.label not in LABELS or sample.id in seen or not sample.text.strip():
                raise DataError(f"{path.name} line {number}: bad label, duplicate or empty text")
            seen.add(sample.id)
            samples.append(sample)
    return samples


def load_all(
    languages: list[str] | None = None, data_dir: Path = DATA_DIR
) -> tuple[dict[str, dict], list[Sample]]:
    base = load_base(data_dir)
    metas: dict[str, dict] = {}
    samples: list[Sample] = []
    for path in language_files(data_dir):
        meta, items = load_language(path, base)
        if languages and meta["code"] not in languages:
            continue
        metas[meta["code"]] = meta
        samples.extend(items)
    missing = set(languages or []) - set(metas)
    if missing:
        raise DataError(f"no data file for language(s): {', '.join(sorted(missing))}")
    return metas, samples
