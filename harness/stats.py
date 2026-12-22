"""Small statistics helpers: Wilson interval, exact McNemar, Holm correction. No dependencies."""
from math import comb, sqrt


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p from the discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    m = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(m + 1)) / 2 ** n)


def holm(pvals):
    """Holm-Bonferroni adjusted p-values, in the input order."""
    idx = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, run = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(idx):
        run = max(run, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = run
    return adj


def fmt(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} [{lo * 100:.0f}, {hi * 100:.0f}]" if n else "n/a"
