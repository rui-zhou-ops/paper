"""Exact outward bounds and a linear pass on clipped dual rows. No road I/O."""

from collections import deque
from fractions import Fraction as F
from math import isqrt
from functools import lru_cache
from space19i_verify import T, row

ETA = F(1, 1000)
PREC = 10**27
METHODS = ("B0", "B1", "B2", "B3", "B3s", "C0", "Cmass", "Cbest", "Cclip")


def length(u):
    """Upper Euclidean norm. Deterministic even if the same term gets subtracted."""
    x = sum(t * t for t in u) * PREC**2
    a = isqrt(x.numerator // x.denominator)
    return F(a + (a * a < x), PREC)


def atan_bounds(d):
    # alternating series, even number of terms
    lo = sum(F((-1) ** i, (2 * i + 1) * d ** (2 * i + 1)) for i in range(22))
    return lo, lo + F(1, 45 * d**45)


def pi_bounds():
    a, b = atan_bounds(5)
    c, d = atan_bounds(239)
    return 16 * a - 4 * d, 16 * b - 4 * c


@lru_cache(None)
def sine2(j, d):
    j = min(j, d - j)
    assert 0 < 2 * j <= d
    if 2 * j == d:
        return F(1), F(1)
    # Rational pi via Machin, 1.57.. bound. Round before taking powers.
    G = 10**20
    a, b = pi_bounds()
    lo, hi = F((a * j * G) // d, G), F(-((-b * j * G) // d), G)
    assert 0 < lo <= hi < a / 2

    def series(x, n):
        s = t = x
        for i in range(1, n):
            t *= -x * x / ((2 * i + 1) * (2 * i))
            s += t
        return s

    return F(series(lo, 12) ** 2 * G // 1, G), F(-(-series(hi, 13) ** 2 * G // 1), G)


def factors(k):
    lo, hi = sine2(1, k + 1)

    def C(z):
        return (2 * (k - 1) * (1 - z) + F(k * k - 4 * k + 6, 3) * z) / (k + 1)

    return max(C(lo), C(hi)), hi


def prepare(y, h, c):
    left, right = c["S"][0], c["S"][-1] + 1
    n = right - left
    H = h[left : right - 1]
    Y = [
        tuple(F(x) - F(a) for x, a in zip(p, y[left], strict=True))
        for p in y[left:right]
    ]
    z = c["Z"]
    R = c["radius"]
    e0 = isqrt((z[2 * n] - R) * T)
    E = F(isqrt((z[2 * n] + R) * T) + 1, T)
    assert 0 < e0 and F(e0, T) <= E
    a = [F(0)] * n
    m = [F(0)] * n
    rows = []
    for l, q in enumerate(c["act"], 2 * n + 1):
        if q < n:
            a[q] = F(z[l] - R, T)
            continue
        coeff, _, cap = row(Y, H, q)
        mid = coeff[len(coeff) - 2][0]
        for i, t in coeff:
            if mid != i:
                m[i] += abs(t) * cap * F(z[l] + R, e0)
        # Any rational vector is allowed. No assumed stationarity of the midpoint.
        u = tuple(
            sum(t * z[2 * i + j] for i, t in coeff) * z[l] / (T * T) for j in range(2)
        )
        rows.append((mid, coeff, u, cap * length(u)))
    assert rows
    return E, Y, a, m, rows


def bound(name, r, a, m, E):
    k = r - 2
    d = k + 1
    uniform = 2 * sum(m) / k
    if name == "B0":
        return E * uniform
    sin2 = min(F(1), F(10, d * d))
    if name == "B1":
        coef = 9
    elif name == "B2":
        coef = 2
    else:
        coef, z = factors(k)
        if name != "B3":
            sin2 = z
    total = sum(
        min(4 * x / d, sin2 * (coef * x * x / w + 4 * x / d)) if w else 4 * x / d
        for w, x in zip(a, m)
    )
    if name == "C0":
        t = min(total, uniform)
        return E * t / (1 + t)
    return E * total


def split(r, E, Y, rows):
    # The rational weights need not sum to one. All shifted copies together
    # multiply every row (including its penalty) by the same positive factor.
    k = r - 2
    w = [sine2(j, k + 1)[1] for j in range(1, k + 1)]
    groups = {}
    for d, coeff, u, cost in rows:
        for j, t in enumerate(w, 1):
            g = groups.setdefault(d - j, [{}, F(0)])
            g[1] += cost * t
            for i, v in coeff:
                f = g[0].setdefault(i, [F(0), F(0)])
                for l in range(2):
                    f[l] += v * t * u[l]
    F0 = M = best = F(0)
    for g, pen in groups.values():
        b = sum(length(f) for f in g.values())
        v = sum(x * y for i, f in g.items() for x, y in zip(f, Y[i])) - pen
        F0 += v
        M += b
        if b:
            best = max(best, v / b)
    assert M > 0 and best <= E
    return E - max(0, F0 / M), E - best


def score_data(Y, rows, t):
    assert t >= 0
    n = len(Y)
    edges = [[] for _ in range(n)]
    for d, coeff, u, p in rows:
        for i, x in coeff:
            a, b = coeff[0][0], coeff[-1][0]
            edges[i].append((a, b, x * u[0], x * u[1], p if i == a else 0))

    def score(i, a=0, b=n - 1):
        x = y = z = F(0)
        for l, r, s, v, p in edges[i]:
            if a <= l and r <= b:
                x += s
                y += v
                z += p
        return Y[i][0] * x + Y[i][1] * y - z - t * length((x, y))

    return score


def clip(n, score, verify=False):
    """Shortest positive score. Widths 2 and 3 are special. None if absent."""
    pref = [F(0)]
    for i in range(n):
        pref.append(pref[-1] + score(i))

    def val(a, b):
        return sum(score(i, a, b) for i in range(a, b + 1))

    win = (n + 1, -1)
    queue = deque()
    L = []
    for b in range(1, n):
        for a in range(max(0, b - 2), b):
            if val(a, b) > 0:
                win = min(win, (b - a + 1, a))
        a = b - 3
        if a < 0:
            continue
        p = pref[a + 2] - score(a, a) - score(a + 1, a)
        while queue and queue[-1][0] >= p:
            queue.pop()
        queue.append((p, a))
        q = pref[b - 1] + score(b - 1, 0, b) + score(b, 0, b)
        while queue and queue[0][0] < q:
            _, start = queue.popleft()
            win = min(win, (b - start + 1, start))
        if verify:
            L.append(p)
            for j, x in enumerate(L):
                assert q - x == val(j, b)
    if verify:
        assert win == min(
            (
                (b - a + 1, a)
                for a in range(n)
                for b in range(a + 1, n)
                if val(a, b) > 0
            ),
            default=(n + 1, -1),
        )
    w, a = win
    if a >= 0:
        assert val(a, a + w - 1) > 0
        return win
    return None


def run(name, data):
    E, Y, a, m, rows = data
    n = len(Y)
    if E < ETA:
        return 0, None
    if name == "Cclip":
        z = clip(n, score_data(Y, rows, E - ETA))
        return min(n, z[0]) if z else n, None
    width = n
    last = None
    for r in range(3, n):
        if name in ("Cmass", "Cbest"):
            last = split(r, E, Y, rows)[int(name == "Cbest")]
        else:
            last = bound(name, r, a, m, E)
        assert last >= 0
        if last < ETA:
            width = min(width, r)
    return width, last
