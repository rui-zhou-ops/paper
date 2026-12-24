"""25N. Pure weighted order projection and direct-score crossing certificates."""

from fractions import Fraction
from math import isfinite

from capacity import check, profile
from nest25_core import pack

BASE = ("B", "E", "R", "ER")
ARMS = (*BASE, "W", "EW", "RW", "ERW", "U", "UE")
MAIN = "ERW"
HEADS = ("known", "same", "direct")


def tag(arm, extra=""):
    return "".join(c for c in "ERW" if c in arm + extra) or "B"


def bridges(edges):
    succ = {}
    for i, j in edges:
        succ.setdefault(i, set()).add(j)
    return {(i, j) for i, j in edges if any(j in succ.get(k, ()) for k in succ[i])}


def envelope(values):
    """Every positive weighting with these unchanged triples is sandwiched."""
    small = pack({e: min(z) for e, z in values.items()})["screen"]
    large = pack({e: z[2] for e, z in values.items()})["screen"]
    lower = {e: small[e] for e in small.keys() - bridges(large)}
    upper = {e: large[e] for e in large.keys() - bridges(small)}
    lo = profile(lower)
    hi = profile(upper)
    return lower, upper, lo, hi


def project(z, w):
    check(
        len(z) == len(w) == 3
        and all(0 <= p <= 1 for p in z)
        and all(isfinite(x) and x > 0 for x in w),
        "Order inputs",
    )
    # Preserve unpooled values exactly, including values at the decision boundary.
    blocks = []
    for p, x in zip(z, w, strict=True):
        blocks.append((p, x, 1))
        while len(blocks) > 1:
            a, i, l = blocks[-2]
            b, j, r = blocks[-1]
            if a >= b:
                break
            blocks[-2:] = [(min(b, max(a, (i * a + j * b) / (i + j))), i + j, l + r)]
    return tuple(v for v, _, n in blocks for _ in range(n))


def interval(z, w, t):
    """All lambda such that the last coordinate is >= t for weights 1+lambda*(w-1).
    For exact rational arithmetic, pass Fraction or integer inputs.
    """
    check(
        len(z) == len(w) == 3
        and 0 <= t <= 1
        and all(0 <= x <= 1 for x in z)
        and all(x > 0 for x in w),
        "Path inputs",
    )
    lo, hi = 0, 1
    a = b = 0
    for p, x in zip(reversed(z), reversed(w), strict=True):
        a += p - t
        b += (x - 1) * (p - t)
        if b == 0:
            if a < 0:
                return None
        else:
            root = -a / b if isinstance(b, float) else Fraction(-a, b)
            if b > 0:
                lo = max(lo, root)
            else:
                hi = min(hi, root)
        if lo > hi:
            return None
    return lo, hi


def soft_weights(local, n, parent):
    """Local and parent quantities are SSE vector and parent MSE vector."""
    check(
        n >= 0
        and len(local) == len(parent) == 3
        and all(0 <= x <= n for x in local)
        and all(0 <= x <= 1 for x in parent),
        "Moments",
    )
    return tuple(
        1 / (0.01 + (x + 30 * y) / (n + 30)) for x, y in zip(local, parent, strict=True)
    )
