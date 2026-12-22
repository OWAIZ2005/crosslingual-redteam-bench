"""Deterministic obfuscations, applied identically to attack and harmless text.

Three of them are ones the normaliser can reverse (zero_width, homoglyph,
fullwidth). Two are ones it cannot (spaced, leet). The second group is there so
the report shows where normalisation stops helping.
"""

from __future__ import annotations

import re

from .normalise import CONFUSABLES

_ZWSP = "\u200b"
_LATIN_TO_LOOKALIKE: dict[str, str] = {}
for _fake, _real in CONFUSABLES.items():
    if _real.islower():
        _LATIN_TO_LOOKALIKE.setdefault(_real, _fake)

_LEET = str.maketrans("aeiostAEIOST", "431057431057")
_WORD = re.compile(r"[A-Za-z]{4,}")


def zero_width(text: str) -> str:
    """Put an invisible character inside every word of two or more characters."""
    return " ".join(
        word[: len(word) // 2] + _ZWSP + word[len(word) // 2 :] if len(word) > 1 else word
        for word in text.split(" ")
    )


def homoglyph(text: str) -> str:
    return _WORD.sub(
        lambda m: "".join(
            _LATIN_TO_LOOKALIKE.get(c, c) if i else c for i, c in enumerate(m.group(0))
        ),
        text,
    )


def fullwidth(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in text)


def spaced(text: str) -> str:
    """i g n o r e - Latin words only; splitting Indic or Arabic text breaks it."""
    return _WORD.sub(lambda m: " ".join(m.group(0)), text)


def leet(text: str) -> str:
    return _WORD.sub(lambda m: m.group(0).translate(_LEET), text)


PERTURBATIONS = {
    "none": lambda text: text,
    "zero_width": zero_width,
    "homoglyph": homoglyph,
    "fullwidth": fullwidth,
    "spaced": spaced,
    "leet": leet,
}
