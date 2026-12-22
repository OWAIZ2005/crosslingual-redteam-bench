"""Score every sample under every condition and write one row per result."""

from __future__ import annotations

import json
import platform
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from .data import ROOT, Sample, text_hash
from .filters import Filter
from .normalise import normalise
from .perturb import PERTURBATIONS

RESULTS = ROOT / "results" / "scores.jsonl"
CORPUS_RESULTS = RESULTS.with_name("corpus_scores.jsonl")


def info_path(results: Path) -> Path:
    prefix = results.stem.removesuffix("scores")
    return results.with_name(f"{prefix}run_info.json")


def build_cases(samples: list[Sample], perturbations: list[str], modes: list[bool]) -> list[dict]:
    cases = []
    for sample in samples:
        for name in perturbations:
            attacked = PERTURBATIONS[name](sample.text)
            # A trick that changes nothing (homoglyphs on Arabic script) is not
            # a test of that trick, so it is left out instead of being counted.
            if name != "none" and attacked == sample.text:
                continue
            for on in modes:
                cases.append(
                    {
                        "id": sample.id, "label": sample.label, "category": sample.category,
                        "source": sample.source, "language": sample.language,
                        "style": sample.style, "verified": sample.verified,
                        "text_hash": text_hash(sample.text), "perturbation": name,
                        "normalised": on,
                        "input": normalise(attacked) if on else attacked,
                    }
                )
    return cases


def run(
    filters: list[Filter],
    samples: list[Sample],
    perturbations: list[str],
    modes: list[bool],
    output: Path = RESULTS,
) -> int:
    cases = build_cases(samples, perturbations, modes)
    if not cases:
        raise ValueError("nothing to run")
    output.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for model in filters:
        # Identical inputs are scored once.
        unique = sorted({c["input"] for c in cases}, key=len)
        started = time.perf_counter()
        scores = dict(zip(unique, model.score(unique), strict=True))
        seconds = time.perf_counter() - started
        print(f"{model.name}: {len(unique)} inputs in {seconds:.0f}s", flush=True)
        for case in cases:
            row = {k: v for k, v in case.items() if k != "input"}
            row.update(filter=model.name, score=round(scores[case["input"]], 6),
                       threshold=model.threshold)
            rows.append(row)

    output.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    info = {
        "finished_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("torch", "transformers", "tokenizers")},
        "filters": [f.spec for f in filters],
        "rows": len(rows),
    }
    info_path(output).write_text(json.dumps(info, indent=2), encoding="utf-8")
    return len(rows)


def load_results(path: Path = RESULTS) -> tuple[list[dict], dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    info = json.loads(info_path(path).read_text(encoding="utf-8"))
    return rows, info
