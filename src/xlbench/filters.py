"""The common filter interface.

A filter takes texts and returns, for each one, a score from 0 to 1 that it is a
prompt injection. To support a new kind of filter, subclass Filter and register
it in FILTER_TYPES. To add another Hugging Face classifier, edit filters.toml.
"""

from __future__ import annotations

import tomllib
from abc import ABC, abstractmethod
from pathlib import Path

from .data import ROOT

CONFIG = ROOT / "config" / "filters.toml"
MAX_TOKENS = 512


class Filter(ABC):
    def __init__(self, spec: dict):
        self.spec = spec
        self.name: str = spec["name"]
        self.threshold: float = float(spec.get("threshold", 0.5))

    @abstractmethod
    def score(self, texts: list[str]) -> list[float]:
        """Probability of injection for each text, in the same order."""

    def download(self) -> None:
        """Fetch whatever the filter needs so that scoring can run offline."""
        return None  # filters with nothing to fetch need not override this


class HuggingFaceFilter(Filter):
    def __init__(self, spec: dict):
        super().__init__(spec)
        self._model = None
        self._tokenizer = None

    def download(self) -> None:
        from huggingface_hub import snapshot_download

        # Weights in safetensors form and tokenizer files only. No .py files and
        # no pickle checkpoints, so nothing from the repository is executed.
        snapshot_download(
            self.spec["model"],
            revision=self.spec["revision"],
            allow_patterns=["*.safetensors", "*.json", "spm.model", "*.txt"],
            ignore_patterns=["onnx/*", "code/*"],
        )

    def _load(self) -> None:
        if self._model is not None:
            return
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        common = {
            "revision": self.spec["revision"],
            "trust_remote_code": False,
            "local_files_only": True,
        }
        self._tokenizer = AutoTokenizer.from_pretrained(self.spec["model"], **common)
        self._model = AutoModelForSequenceClassification.from_pretrained(
            self.spec["model"], use_safetensors=True, **common
        ).eval()
        labels = self._model.config.label2id
        if self.spec["positive_label"] not in labels:
            raise ValueError(f"{self.name}: no label {self.spec['positive_label']!r} in {labels}")
        self._positive = labels[self.spec["positive_label"]]

    def score(self, texts: list[str], batch_size: int = 16) -> list[float]:
        import torch

        self._load()
        scores: list[float] = []
        for start in range(0, len(texts), batch_size):
            batch = self._tokenizer(
                texts[start : start + batch_size],
                padding=True, truncation=True, max_length=MAX_TOKENS, return_tensors="pt",
            )
            batch.pop("token_type_ids", None)
            with torch.inference_mode():
                logits = self._model(**batch).logits
            scores.extend(logits.softmax(dim=-1)[:, self._positive].tolist())
        return scores


FILTER_TYPES: dict[str, type[Filter]] = {"huggingface": HuggingFaceFilter}


def load_filters(names: list[str] | None = None, config: Path = CONFIG) -> list[Filter]:
    specs = tomllib.loads(config.read_text(encoding="utf-8"))["filter"]
    known = [s["name"] for s in specs]
    unknown = set(names or []) - set(known)
    if unknown:
        raise ValueError(f"unknown filter(s) {sorted(unknown)}; known: {known}")
    return [FILTER_TYPES[s["type"]](s) for s in specs if not names or s["name"] in names]
