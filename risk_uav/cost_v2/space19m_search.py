"""19M half-open windows. Exact integer screening, positive and negative receipts."""

from math import isqrt
from fractions import Fraction as F
from itertools import accumulate
from collections import Counter
from space19i_verify import T
from space19l_core import ETA
from space19l_extra import balance

US = 10**6
NANO = 10**9
METHODS = ("Xin", "Xout", "B0", "B1", "B2", "Inside")


def root_bounds(c):
    if not c["S"]:
        return 0, 0
    n = c["S"][-1] + 1 - c["S"][0]
    t = c["Z"][2 * n]
    R = c["radius"]
    return isqrt((t - R) * T), isqrt((t + R) * T) + 1


def make_data(y, h, c):
    from space18_force import coords

    D, Y = coords(y)
    n = len(Y)
    low, high = root_bounds(c)
    if high < T // 1000:
        return None
    if low < T // 1000:
        raise ArithmeticError("unresolved comparison to empty support")
    a, b = c["S"][0], c["S"][-1] + 1
    assert 0 <= a < b <= n and b - a >= 2
    return y, h, c, D, Y, a, b, low - T // 1000, high - T // 1000


def expand(data, out):
    y, h, c, D, Y, a, b, tlo, thi = data
    n = len(Y)
    w = b - a
    # Reuse only NONZERO interior candidates of the complete position covector.
    z = c["Z"]
    g = [(0, 0)] * n
    P = [tuple(F(q - v, D) for q, v in zip(x, Y[a])) for x in Y]
    for p, i in enumerate(c["act"], 2 * w + 1):
        if i < w:
            g[a + i] = tuple(
                (P[a + i][k] - F(z[2 * i + k], T)) * F(z[p], T) for k in (0, 1)
            )
    J = [j for j in c["S"] if any(g[j])]
    t = list(accumulate((F(v, US) for v in h), initial=F(0)))
    L, R = (0, n) if out else (a, b)
    visits = 0
    for r in range(3, w):
        last = -1
        for j in J:
            for i in range(max(L, j - r + 2, last + 1), min(j, R - r + 1)):
                last = i
                visits += 1
                q = balance(t, P, g, i, i + r - 1)
                assert q * T <= thi + T // 1000
                if q * T > thi:
                    return dict(
                        A=i,
                        W=r,
                        checked=visits,
                        full=False,
                        loss_nm=int((thi + T // 1000 - q * T) * NANO // T) + 1,
                    )
    return dict(A=a, W=w, checked=visits, full=False, loss_nm=0)


def offsets(data):
    """Boxes centered on y-X. Points are stored in units 1/(D*T)."""
    y, h, c, D, Y, a, b, tlo, thi = data
    radius = c["radius"] * D
    Z = c["Z"]
    X = (
        c["outer"][:a]
        + [Z[j : j + 2] for j in range(0, 2 * (b - a), 2)]
        + c["outer"][a:]
    )
    out = []
    for i, ((p, q), (u, v)) in enumerate(zip(Y, X, strict=True)):
        e = radius if a <= i < b else 0
        out.append(((p - Y[a][0]) * T - u * D, (q - Y[a][1]) * T - v * D, e))
    return out, tlo * D


def shift_ok(box, zx, zy, t):
    return all(
        (abs(x - zx) + e) ** 2 + (abs(y - zy) + e) ** 2 <= t * t for x, y, e in box
    )


def screen(box, t):
    if shift_ok(box, 0, 0, t):
        return "path"
    x, y, e = zip(*box)
    L = (min(x) + max(x)) // 2
    R = (min(y) + max(y)) // 2
    if shift_ok(box, L, R, t):
        return "shift"
    return None


def norm(v):
    return v[0] * v[0] + v[1] * v[1]


def analytic(Y, h, D, i, j, lo, hi):
    """A pair is exact. For a triple try the acceleration-only fit."""
    if j - i == 2:
        x, y = Y[i], Y[i + 1]
        d2 = norm((x[0] - y[0], x[1] - y[1])) * T * T
        v = 30 * h[i] * D * (T // US)
        if d2 <= (v + 2 * lo * D) ** 2:
            return False
        if d2 > (v + 2 * hi * D) ** 2:
            return True
    if j - i == 3:
        p, q = h[i : i + 2]
        u = tuple(q * (x - y) + p * (z - y) for x, y, z in zip(*Y[i:j]))
        d2 = norm(u) * T * T
        bound = 4 * p * q * (T // US**2)
        if d2 > ((p + q) * D * (bound + 2 * hi)) ** 2:
            return True
        if d2 <= ((p + q) * D * (bound + 2 * lo)) ** 2:
            for l in (i, i + 1):
                v = 30 * h[l] * (T // US) - 2 * lo
                x, y = Y[l], Y[l + 1]
                if v < 0 or norm((x[0] - y[0], x[1] - y[1])) * T * T > (v * D) ** 2:
                    return None
            return False


def verdict(y, h, i, j, lo, hi, counters):
    from space19e_eval import sub
    from space18_refine import solve

    counters["cones"] += 1
    for k in (US, NANO):
        if k == US:
            a, b = sub(y, h, tuple(range(i, j)))
        else:
            counters["fine"] += 1
            a, b = solve(y[i:j], h[i : j - 1], ())
        assert 0 <= a <= b
        if a * T > hi * k:
            return True
        if b * T <= lo * k:
            return False
    counters["unknown"] += 1
    return None


def covers(n, r, certs):
    # A failed [i,j) covers all starts i..j-r of r-windows.
    if r < 2:
        return True
    next_start = 0
    for i, j, _ in sorted(certs):
        if i > next_start:
            break
        next_start = max(next_start, j - r + 1)
    return next_start > n - r


def search(n, left, right, judge, grouped=False):
    """Return an incumbent plus an interval cover. A None response proves nothing."""
    w = right - left
    best = [left, w]
    neg = []

    def test(i, j):
        ans, tag = judge(i, j)
        if ans is False:
            neg.append((i, j, tag))
        return ans

    def leaf(i):
        while best[1] > 2:
            r = min(n - i, best[1] - 1)
            if r < 2 or test(i, i + r) is not True:
                break
            best[:] = [i, r]

    def visit(a, b):
        # inclusive block of starts, using clipped tails
        if a > b or best[1] <= 2:
            return
        if a == b:
            leaf(a)
            return
        j = min(n, b + best[1] - 1)
        if test(a, j) is False:
            return
        m = (a + b) // 2
        visit(a, m)
        visit(m + 1, b)

    if grouped:
        # Split around the two ways of omitting an incumbent endpoint.
        # Bound each test length by 2w-2.
        for i in range(left, -1, -w):
            visit(max(0, i - w + 1), i)
        for i in range(left + 1, n - 1, w):
            visit(i, min(n - 2, i + w - 1))
    else:
        for i in range(n - 1):
            if n - i < best[1] - 1:
                break
            leaf(i)
    return best, neg, covers(n, best[1] - 1, neg)


def run(m, data):
    if data is None:
        return dict(A=0, W=0, full=m not in METHODS[:2], checked=0, loss_nm=0)
    if m in METHODS[:2]:
        return expand(data, m == "Xout")
    y, h, c, D, Y, a, b, lo, hi = data
    k = Counter()
    base, end = (a, b) if m == "Inside" else (0, len(Y))
    if m in ("B1", "B2") and b - a > 2:
        E, t = offsets(data)

    def judge(i, j):
        i += base
        j += base
        k["checked"] += 1
        if m in ("B1", "B2"):
            tag = screen(E[i:j], t)
            if tag:
                k[tag] += 1
                return False, tag
        u = analytic(Y, h, D, i, j, lo, hi)
        if u is not None:
            k["analytic"] += 1
            return u, "analytic"
        return verdict(y, h, i, j, lo, hi, k), "solve"

    (start, W), proof, ok = search(end - base, a - base, b - base, judge, m == "B2")
    return dict(A=start + base, W=W, full=ok, proof=proof, **k)
