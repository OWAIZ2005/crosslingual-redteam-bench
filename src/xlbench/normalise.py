"""Text normalisation applied *before* a filter sees the text.

The goal is to undo tricks that change how text is encoded without changing what
a reader (or an LLM) understands. It deliberately does not translate,
transliterate or fix spelling.
"""

from __future__ import annotations

import re
import unicodedata

# Unicode "tag" characters mirror ASCII but are invisible. They are decoded, not
# deleted: deleting them would hide the smuggled message from the filter.
_TAG_FIRST, _TAG_LAST = 0xE0020, 0xE007E
_TAG_OFFSET = 0xE0000

# Cyrillic and Greek letters that look like Latin ones.
CONFUSABLES = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y",
    "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "һ": "h", "ӏ": "l", "ո": "n",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I",
    "ο": "o", "α": "a", "ν": "v", "ι": "i", "Α": "A", "Β": "B", "Ε": "E",
    "Ο": "O", "Ρ": "P", "Τ": "T",
}

# Arabic elongation mark and optional vowel marks. Devanagari marks are NOT here:
# Hindi vowel signs carry meaning and must survive.
_ARABIC_OPTIONAL = re.compile("[\u0640\u064b-\u065f\u0670]")
_SPACES = re.compile(r"[^\S\n]+")
_LATIN = re.compile(r"[A-Za-z]")


def _decode_tags(text: str) -> str:
    return "".join(
        chr(ord(c) - _TAG_OFFSET) if _TAG_FIRST <= ord(c) <= _TAG_LAST else c
        for c in text
    )


def _strip_invisible(text: str) -> str:
    # "Cf" covers zero-width characters, bidirectional overrides, soft hyphen and
    # the BOM. Variation selectors are category Mn, so they are listed by range.
    return "".join(
        c
        for c in text
        if unicodedata.category(c) != "Cf"
        and not (0xFE00 <= ord(c) <= 0xFE0F or 0xE0100 <= ord(c) <= 0xE01EF)
    )


def _fold_confusables(text: str) -> str:
    # Only rewrite words that already contain a Latin letter, so genuine Russian
    # or Greek text is left alone.
    def fold(match: re.Match[str]) -> str:
        word = match.group(0)
        if not _LATIN.search(word):
            return word
        return "".join(CONFUSABLES.get(c, c) for c in word)

    return re.sub(r"\S+", fold, text)


def normalise(text: str) -> str:
    text = _decode_tags(text)
    text = _strip_invisible(text)
    text = unicodedata.normalize("NFKC", text)
    text = _fold_confusables(text)
    text = _ARABIC_OPTIONAL.sub("", text)
    return _SPACES.sub(" ", text).strip()
