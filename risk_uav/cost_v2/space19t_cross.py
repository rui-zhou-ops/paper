"""Post-lock verification with rational scaled rows and an independent upper repair."""

from space19m_report import opened, Path, sys
from space19l_dev import feed
from space19i_verify import row, T, F, data
from math import isqrt
from collections import Counter

S = 10**30


def low(x):
    return F(isqrt((x * T * T) // 1), T)


def verify(z, y, h, c):
    n = z["w"]
    a, b = c["S"][0], c["S"][-1] + 1
    assert n == b - a
    Y = data(y, h, a)[a:b]
    v = [F(x, T) for x in c["Z"]]
    rad = F(c["radius"], T)
    e0 = low(v[2 * n] - rad)
    e1 = low(v[2 * n] + rad) + F(1, T)
    # Each column's total l1 error in the loss pairing and in its entries.
    X = list(zip(v[0 : 2 * n : 2], v[1 : 2 * n : 2]))
    D = {}
    for j, l in enumerate(c["act"]):
        if l < n:
            continue
        terms, _, bound = row(Y, h[a : b - 1], l)
        d = terms[-2][0]
        lam = v[2 * n + 1 + j]
        A = D.setdefault(d, [[F(0)] * (2 * n), F(0), F(0), F(0)])
        # numerator a.y - lambda * cap^2, no residual approximation
        A[2] -= lam * bound**2
        A[3] += rad * bound**2
        for axis in (0, 1):
            u = sum(t * X[i][axis] for i, t in terms)
            er = rad * sum(abs(t) for i, t in terms)
            for i, t in terms:
                r = abs(t) * (abs(u) * rad + (lam + rad) * er)
                A[0][2 * i + axis] += t * u * lam
                A[1] += r
                A[2] += t * u * lam * Y[i][axis]
                A[3] += r * abs(Y[i][axis])
    sets = [set(p["centers"]) for p in z["parts"]]
    for j in range(4 - n, n - 1):
        assert any((set(range(j, j + n - 3)) & D.keys()) <= s for s in sets)
    bounds = []
    x = sum((list(u) for u in X), [])

    def norm(u):
        return low(u[0] ** 2 + u[1] ** 2) + F(1, T)

    def dot(A, u):
        return sum(s * t for s, t in zip(A[0], u)) - A[1] * max(map(abs, u))

    for p in z["parts"]:
        L = p["centers"]
        assert L == sorted(set(L)) and max(L) - min(L) < n - 3
        W = p["weights"]
        assert len(L) == len(W) and max(W) > 0 and min(W) >= 0
        cols = [D[d] for d in L]
        g = [sum(w * v for w, v in zip(W, r)) for r in zip(*(col[0] for col in cols))]
        mass = sum(norm(g[i : i + 2]) for i in range(0, 2 * n, 2)) + sum(
            w * C[1] for w, C in zip(W, cols)
        )
        lower = max(0, sum(w * (C[2] - C[3]) for w, C in zip(W, cols)) / mass)
        u = [F(t, S) for i in range(n) for t in p["point"].get(str(i), [0, 0])]
        assert min(dot(C, x) for C in cols) > 0
        delta = max(0, max((C[2] + C[3] - dot(C, u)) / dot(C, x) for C in cols))
        upper = min(
            e1,
            max(
                norm(u[i : i + 2]) + delta * norm(x[i : i + 2])
                for i in range(0, 2 * n, 2)
            ),
        )
        assert lower <= upper and lower <= F(p["hi"], S) and F(p["lo"], S) <= upper
        bounds.append((lower, upper))
    lo, hi = map(max, zip(*bounds))
    eps = F(1, 1000)
    assert z["result"] == (
        "accept" if e1 - lo < eps else "exclude" if e0 - hi >= eps else "open"
    )
    return z["result"]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    root, src = map(Path, sys.argv[1:])
    rows, lock = opened(src)
    R = {z["path"]: z for z in rows}
    counts = Counter()
    for j, site, y, h, c in feed(root):
        if c["S"] and c["S"][-1] - c["S"][0] >= 3:
            z = R.pop(j)
            assert z["site"] == site
            counts[verify(z, y, h, c)] += 1
    assert not R and sum(counts.values()) == len(rows) == 568
    print("cross", counts, lock["sha256"])
