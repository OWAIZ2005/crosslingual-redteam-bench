"""The statistics used in the report. Standard library only, so each is easy to check."""

from __future__ import annotations

from math import comb, sqrt

Z95 = 1.959963984540054


def wilson(successes: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for a proportion.

    Unlike the textbook p +/- z*sqrt(p(1-p)/n), it stays inside 0..1 and gives a
    sensible width when the rate is 0% or 100%.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= successes <= n:
        raise ValueError("successes must be between 0 and n")
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    low = 0.0 if successes == 0 else max(0.0, centre - half)
    high = 1.0 if successes == n else min(1.0, centre + half)
    return low, high


def mcnemar_exact(only_first: int, only_second: int) -> float:
    """Two-sided exact McNemar p-value for paired yes/no results.

    Takes the two disagreement counts: prompts flagged in condition A but not B,
    and in B but not A. Prompts that agree carry no information about a change.
    """
    n = only_first + only_second
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(only_first, only_second) + 1)) / 2**n
    return min(1.0, 2 * tail)


def auc(positive: list[float], negative: list[float]) -> float:
    """Chance that a random attack scores above a random harmless prompt.

    It does not depend on the threshold, so it separates "this filter cannot
    tell them apart" from "the 0.5 cut-off is badly placed for this language".
    """
    if not positive or not negative:
        raise ValueError("need both classes")
    wins = sum((p > q) + 0.5 * (p == q) for p in positive for q in negative)
    return wins / (len(positive) * len(negative))
