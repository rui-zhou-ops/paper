"""25M. Public order constraints and label-free, integer matching routines."""

from fractions import Fraction
from itertools import product

from capacity import LIMIT, UNIT, check, layers, profile
from select25_opt import price, witnesses

ARMS = tuple(a + s + t for a, s, t in product("APC", ("", "S"), ("", "T")))
MAIN = "CST"
EVENTS = ("known", "same", "direct")
STEPS = ("q", "r", "d")


def project(values):
    """Pooled adjacent violators, decreasing, unit weights."""
    check(len(values) == 3 and all(0 <= x <= 1 for x in values), "Probabilities")
    blocks = []
    for x in values:
        blocks.append((x, 1))
        while len(blocks) > 1:
            a, i = blocks[-2]
            b, j = blocks[-1]
            if a * j >= b * i:
                break
            blocks[-2:] = [(a + b, i + j)]
    return tuple(s / n for s, n in blocks for _ in range(n))


def nested(q, r, d):
    check(all(0 <= p <= 1 for p in (q, r, d)), "Factors")
    return q, q * r, q * r * d


def pack(scores):
    costs = {e: price(p) for e, p in scores.items()}
    check(
        all((p >= 0.5) == (2 * costs[e] <= UNIT) for e, p in scores.items()), "Rounding"
    )
    return layers(costs)


def cap(costs):
    return max(k for k, total in enumerate(costs) if total <= LIMIT * k)


def optimum(w):
    """At maximum feasible size, return a minimum-cost witness and its profile."""
    curve = profile(w)
    k = cap(curve)
    selected = witnesses(w, k)[-1]
    check(len(selected) == k and sum(w[e] for e in selected) == curve[k], "Witness")
    return selected, curve


def threshold(a, b, k):
    """Exact least uniform fractional correction on a FIXED graph at quota k.
    a,b: costs at t=0 and t=1. None means impossible even at t=1.
    """
    check(
        k >= 0 and a.keys() == b.keys() and all(0 <= b[e] <= a[e] for e in a),
        "Endpoints",
    )
    if k <= cap(profile(a)):
        return Fraction(0)
    return _descent(a, b, k)


def _descent(a, b, k):
    """Precondition: no size-k matching meets the budget at zero."""
    t = Fraction(1)
    while True:
        n, h = t.numerator, t.denominator
        w = {e: (h - n) * x + n * b[e] for e, x in a.items()}
        paths = witnesses(w, k)
        if len(paths) <= k:
            return None
        path = paths[k]
        excess = sum(a[e] for e in path) - k * LIMIT
        gain = sum(a[e] - b[e] for e in path)
        if excess * h > n * gain:
            check(t == 1, "Lost feasible witness")
            return None
        check(excess > 0 and gain > 0, "Original quota already feasible")
        candidate = Fraction(excess, gain)
        if t == candidate:
            return t
        check(0 < candidate < t, "Fractional descent")
        t = candidate


def slot_thresholds(a, b):
    check(a.keys() == b.keys() and all(0 <= b[e] <= a[e] for e in a), "Endpoints")
    lo, hi = cap(profile(a)), cap(profile(b))
    ts = [Fraction(0)] * lo
    for k in range(lo + 1, hi + 1):
        u = _descent(a, b, k)
        check(u is not None and 0 < u <= 1 and (not ts or ts[-1] <= u), "Slot order")
        ts.append(u)
    return ts


def unlock(pairs, target):
    """Pairs of (video, threshold). No cross-video transfer of risk."""
    slots = sorted(t for _, t in pairs)
    check(target > 0, "Target")
    return {
        "start": slots.count(0),
        "ceiling": len(slots),
        "required": str(slots[target - 1]) if len(slots) >= target else "",
        "deficit": max(0, target - len(slots)),
    }
