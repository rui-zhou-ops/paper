"""Exact rational steering. Coordinates in metres, times in seconds."""

from fractions import Fraction as F
from itertools import accumulate


def scale(a, x):
    return tuple(a * t for t in x)


def add(x, y):
    return tuple(a + b for a, b in zip(x, y))


def sub(x, y):
    return tuple(a - b for a, b in zip(x, y))


def sq(x):
    return sum(t * t for t in x)


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def valid(h, e, f, u, w, d, v, V=30, A=8):
    T = sum(h)
    mids = [t - r / 2 for t, r in zip(accumulate(h), h)]
    knots = [-e, *mids, T + f]
    vel = [u, *v, w]
    return (
        len(h) == len(v)
        and all(sq(x) <= V * V for x in vel)
        and all(
            sq(sub(x, y)) <= (A * (a - b)) ** 2
            for x, y, a, b in zip(vel, vel[1:], knots, knots[1:])
        )
        and tuple(dot(h, c) for c in zip(*v)) == d
    )


def ramp(h, e, f, u, w, d, p, r, V=30, A=8):
    T = sum(h)
    m = [t - k / 2 for t, k in zip(accumulate(h), h)]
    a = [max(0, 1 - (t + e) / p) for t in m]
    b = [max(0, 1 - (T + f - t) / r) for t in m]
    P, Q = dot(h, a), dot(h, b)
    H = T - P - Q
    if H <= 0:
        return None
    c = scale(1 / H, sub(sub(d, scale(P, u)), scale(Q, w)))
    v = [add(add(scale(x, u), scale(y, w)), scale(1 - x - y, c)) for x, y in zip(a, b)]
    if valid(h, e, f, u, w, d, v, V, A):
        return v
    return None


def universal(h, e, f, V=30, A=8):
    T = sum(h)
    B = F(2 * V, A)
    mids = [t - r / 2 for t, r in zip(accumulate(h), h)]
    P = sum(r * max(0, 1 - (x + e) / B) for x, r in zip(mids, h))
    Q = sum(r * max(0, 1 - (T + f - x) / B) for x, r in zip(mids, h))
    return V * (T - 2 * (P + Q))


def connect(h, e, f, u, w, d):
    T = sum(h)
    H = T + e + f
    radius = universal(h, e, f)
    sufficient = H >= F(15, 2) and radius >= 0 and sq(d) <= radius * radius
    if sufficient:
        # P+Q<T. The bounded-slope overlapping construction applies.
        v = ramp(h, e, f, u, w, d, F(15, 2), F(15, 2))
        assert v is not None
        return "uniform"
    for p, r in (
        (H / 2, H / 2),
        (H / 4, H / 4),
        (H / 3, 2 * H / 3),
        (2 * H / 3, H / 3),
    ):
        if ramp(h, e, f, u, w, d, p, r) is not None:
            return "actual"
    return "miss"


def scalar(h, e, f, u, w, d, V=30, A=8):
    # Exact interpolation for one dimension, including overlapping ramps.
    T = sum(h)
    if max(abs(u), abs(w)) > V or abs(u - w) > A * (T + e + f):
        return None
    mids = [t - k / 2 for t, k in zip(accumulate(h), h)]
    lo = [max(-V, u - A * (x + e), w - A * (T + f - x)) for x in mids]
    hi = [min(V, u + A * (x + e), w + A * (T + f - x)) for x in mids]
    a, b = dot(h, lo), dot(h, hi)
    if not a <= d <= b:
        return None
    t = (d - a) / (b - a) if a < b else F(0)
    return [((1 - t) * l + t * r,) for l, r in zip(lo, hi)]
