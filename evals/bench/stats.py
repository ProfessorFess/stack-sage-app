"""Small, dependency-free statistics for benchmark results."""
from __future__ import annotations

import math
import random
from collections.abc import Sequence

Z95 = 1.959964


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """95% Wilson score interval for a proportion k/n (well-behaved near 0% and 100%)."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def percentile(xs: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile, q in [0, 100]."""
    if not xs:
        return 0.0
    s = sorted(xs)
    pos = (len(s) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def mcnemar(a: Sequence[bool], b: Sequence[bool]) -> dict:
    """Paired comparison of two systems on the same questions (exact binomial test on discordant pairs)."""
    only_a = sum(1 for x, y in zip(a, b, strict=False) if x and not y)
    only_b = sum(1 for x, y in zip(a, b, strict=False) if y and not x)
    n = only_a + only_b
    if n == 0:
        p = 1.0
    else:
        k = min(only_a, only_b)
        p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)
    return {"only_first_correct": only_a, "only_second_correct": only_b, "p_value": round(p, 4)}


def bootstrap_diff(a: Sequence[bool], b: Sequence[bool], iters: int = 4000, seed: int = 0) -> tuple[float, float]:
    """95% bootstrap interval for accuracy(a) - accuracy(b) on paired questions."""
    rng = random.Random(seed)
    n = len(a)
    if n == 0:
        return (0.0, 0.0)
    diffs = []
    for _ in range(iters):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(sum(a[i] - b[i] for i in idx) / n)
    diffs.sort()
    return (diffs[int(0.025 * iters)], diffs[int(0.975 * iters)])


def agreement(a: Sequence[bool], b: Sequence[bool]) -> dict:
    """Raw agreement and Cohen's kappa between two graders (or two runs)."""
    n = len(a)
    if n == 0:
        return {"n": 0, "agreement": 0.0, "kappa": 0.0}
    agree = sum(1 for x, y in zip(a, b, strict=False) if x == y) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (agree - pe) / (1 - pe) if pe < 1 else 1.0
    return {"n": n, "agreement": round(agree, 4), "kappa": round(kappa, 3)}
