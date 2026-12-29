"""Post-seal independent arithmetic check. Scaled motion rows, global error, no cone solver."""

from space19i_verify import row, T, F
from space19m_report import opened, Path, sys
from space19l_dev import feed
from math import isqrt
from collections import Counter

UNIT = 10**15
EPS = F(1, 1000)


def norm(q):
    v = sum(t * t for t in q)
    return F(isqrt((v * T * T) // 1), T)


def inspect(h, c, z):
    first, last = c["S"][0], c["S"][-1]
    n = last - first + 1
    k = n - 3
    v = [F(t, T) for t in c["Z"]]
    r = F(c["radius"], T)
    e = F(isqrt(((v[2 * n] - r) * T * T) // 1), T)
    high = F(isqrt(((v[2 * n] + r) * T * T) // 1) + 1, T)
    assert high >= e >= EPS
    weights = z["weights"]
    test = z["directions"]
    assert len(weights) == k and min(weights) >= 0 and sum(weights) > 0
    assert len(test) == n * (k + 2) and all(x * x + y * y <= UNIT**2 for x, y in test)
    U = [F(0)] * k
    table = [[F(0), F(0)] for d in test]
    error = F(0)
    g = [[F(0), F(0)] for _ in range(n)]
    for idx, j in enumerate(c["act"]):
        if j < n:
            continue
        A, _, _ = row([(0, 0)] * n, h[first:last], j)
        center = A[-2][0]
        p = v[2 * n + 1 + idx]
        rad = sum(abs(t) for _, t in A) * r
        for axis in (0, 1):
            rx = sum(t * v[2 * i + axis] for i, t in A)
            for i, t in A:
                error += abs(t) * (r * abs(rx) + rad * (abs(p) + r))
                val = t * rx * p
                g[i][axis] += val
                for b, w in enumerate(weights):
                    loc = (k + 2) * i + (b + 1) + (i - center)
                    assert i * (k + 2) <= loc < (i + 1) * (k + 2)
                    table[loc][axis] += w * val
                    U[b] += test[loc][axis] * val
    # The same l1 error applies to every normalized mixture and every unit test.
    mass = sum(map(norm, g))
    assert mass - error <= high and mass + error + F(n, T) >= e
    lo = min(U) / UNIT - error
    hi = (sum(map(norm, table)) + F(len(table), T)) / sum(weights) + error
    assert lo <= hi
    if z["result"] == "exclude":
        assert lo * (e - EPS) >= v[2 * n] + r
    elif z["result"] == "accept":
        assert hi * (high - EPS) < v[2 * n] - r
    else:
        assert z["result"] == "open"


def main(root, src):
    X, lock = opened(src)
    D = {z["path"]: z for z in X}
    counts = Counter()
    for p, s, y, h, c in feed(root):
        if not c["S"] or c["S"][-1] - c["S"][0] < 3:
            continue
        x = D.pop(p)
        assert s == x["site"]
        inspect(h, c, x)
        counts[x["result"]] += 1
    assert len(X) == 568 and not D and sum(counts.values()) == 568
    print(lock["sha256"], counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(*map(Path, sys.argv[1:]))
