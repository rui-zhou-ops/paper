"""Local interval tests added to the sealed 19M comparison. Coordinates in m, h in us."""

from collections import Counter
from space19m_search import analytic, offsets, screen, run, search, verdict, norm, T, US

METHODS = ("N0", "N1", "N2", "N3", "N4")


def box_center(points, lim):
    u, v, _ = zip(*points)
    x, y = min(u) + max(u), min(v) + max(v)
    return all(
        (abs(2 * a - x) + 2 * e) ** 2 + (abs(2 * b - y) + 2 * e) ** 2 <= (2 * lim) ** 2
        for a, b, e in points
    )


def local(Y, h, D, lo, hi):
    """Use endpoint chord with physical slope cap, and a lower bound for every interior index."""
    H = sum(h)
    dx, dy = (v - u for u, v in zip(Y[0], Y[-1]))
    line = norm((dx, dy)) * US**2 <= (30 * D * H) ** 2
    pts = [(0, 0, 0), (0, 0, 0)]
    p = 0
    for step, (a, b) in zip(h[:-1], Y[1:-1], strict=True):
        p += step
        v = ((a - Y[0][0]) * H - p * dx, (b - Y[0][1]) * H - p * dy)
        if norm(v) * T * T > (D * H * (2 * hi + 4 * p * (H - p) * (T // US**2))) ** 2:
            return True, "triple"
        if line:
            pts.append((v[0] * T, v[1] * T, 0))
    if line and box_center(pts, D * H * lo):
        return False, "line"
    return None, None


def drift(Y, h, D, E, lim):
    """All boxes describe y-X in units 1/(DT). X is a certified feasible path."""
    H = sum(h)
    dx, dy = E[-1][0] - E[0][0], E[-1][1] - E[0][1]
    pts = [tuple(H * a for a in E[0])]
    p = 0
    for l, step in enumerate(h):
        p += step
        x, y, e = E[l + 1]
        u, v, f = E[l]
        X = ((Y[l + 1][0] - Y[l][0]) * T - (x - u)) * H + step * dx
        W = ((Y[l + 1][1] - Y[l][1]) * T - (y - v)) * H + step * dy
        err = (e + f) * H
        if (abs(X) + err) ** 2 + (abs(W) + err) ** 2 > (
            30 * D * (T // US) * step * H
        ) ** 2:
            return False
        pts.append((x * H - p * dx, y * H - p * dy, e * H))
    return box_center(pts, lim * H)


def evaluate(m, data):
    assert m in METHODS
    if m in METHODS[:2] or data is None:
        return run("B2" if m == "N1" else "B1", data)
    y, h, c, D, Y, a, b, lo, hi = data
    k = Counter()
    if b - a > 2:
        E, t = offsets(data)

    def judge(i, j):
        k["checked"] += 1
        tag = screen(E[i:j], t)
        if tag:
            k[tag] += 1
            return False, tag
        u = analytic(Y, h, D, i, j, lo, hi)
        if u is not None:
            k["analytic"] += 1
            return u, "analytic"
        if m in ("N3", "N4"):
            val, tag = local(Y[i:j], h[i : j - 1], D, lo, hi)
            if tag:
                k[tag] += 1
                return val, tag
        if m in ("N2", "N4") and drift(Y[i:j], h[i : j - 1], D, E[i:j], t):
            k["drift"] += 1
            return False, "drift"
        return verdict(y, h, i, j, lo, hi, k), "solve"

    (A, W), neg, ok = search(len(Y), a, b, judge, m == "N4")
    return dict(A=A, W=W, full=ok, proof=neg, **k)
