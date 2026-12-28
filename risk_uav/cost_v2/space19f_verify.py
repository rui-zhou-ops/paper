"""Data-free exact tests for the 19F geometry and sample refinement proofs."""

from itertools import product
from space19f_sharp import exact, F, scale, US, envelope, accumulate
from space19f_bridge import scalar, universal, valid


def grids():
    total = found = scalar_tests = integer = 0
    for H in [
        (10,),
        (2, 3),
        (1, 8, 1),
        (2, 4, 6),
        (10, 1, 3, 1),
        (3, 8, 2, 4),
        (7, 1, 1, 5, 1),
    ]:
        h = list(map(F, H))
        for e, f in [(F(0), F(0)), (F(1, 2), F(1, 2)), (F(4), F(2))]:
            for u, w in product((None, 0, 10, 30), repeat=2):
                result = exact(h, e, f, u, w)
                total += 1
                if result is None:
                    assert 8 * (sum(h) + e + f) < u + w
                    continue
                R, path = result
                if R < 0:
                    continue
                a = (F(3, 5), F(4, 5))
                for v in ((1, 0), (-1, 0), a):
                    for z in ((0, 1), (-1, 0), a):
                        path(scale(u or 0, v), scale(w or 0, z), scale(R, a))
                        found += 1
                if None not in (u, w):
                    v = scalar(h, e, f, -u, -w, R)
                    assert v is not None and valid(h, e, f, (-u,), (-w,), (R,), v)
                    assert scalar(h, e, f, -u, -w, R + F(1, 10**9)) is None
                    scalar_tests += 1
    h = [F(10)]
    assert universal(h, F(1, 2), F(1, 2)) == -20
    assert exact(h, F(1, 2), F(1, 2), 30, 30)[0] == 140
    for h in (
        [100003, 90477, 439991, 10000001, 1689933, 50003, 5123321],
        [10**6, 10**7, 10**6],
        [1200000, 3300000, 5300000, 4800000, 1700000, 6500000, 2300000],
    ):
        t = list(accumulate(h, initial=0))
        R = envelope(t, h)
        for i in range(len(h)):
            for j in range(i + 1, len(h) + 1):
                for l, r in product((False, True), repeat=2):
                    if (l and i == 0) or (r and j == len(h)):
                        continue
                    e = F(h[i - 1], 2 * US) if l else F(0)
                    f = F(h[j], 2 * US) if r else F(0)
                    H = [F(d, US) for d in h[i:j]]
                    z = exact(H, e, f, 30 if l else None, 30 if r else None)
                    assert R(i, j, l, r) == (-1 if z is None else z[0] * US**2)
                    if z is not None and l and r:
                        assert R(i, j, l, r, True) == universal(H, e, f) * US**2
                    integer += 1
    return total, found, scalar_tests, integer


def refine():
    anchors = [F(x, 2) for x in (-3, -1, 1, 3)]

    def x(t):
        return -4 * t * abs(t)

    def y(t):
        return x(t) + (F((-1) ** anchors.index(t), 10) if t in anchors else 0)

    def z(j, t):
        if j >= 2:
            return -z(3 - j, -t)
        return (4 * (1 - t) - (40 * min(t, 0) ** 2 if not j else 0)) / 1000

    def check(G, fn):
        h = [b - a for a, b in zip(G, G[1:])]
        v = [(fn(b) - fn(a)) / r for a, b, r in zip(G, G[1:], h)]
        assert max(map(abs, v)) <= 30
        assert all(abs(a - b) <= 4 * (l + r) for a, b, l, r in zip(v, v[1:], h, h[1:]))

    check(anchors, y)
    count = 0
    for mask in range(256):
        G = sorted(
            anchors
            + [F(0)]
            + [
                F(p, 17)
                for i, p in enumerate((-23, -20, -13, -5, -2, 1, 11, 18))
                if (mask >> i) & 1
            ]
        )
        check(G, x)
        for j, s in enumerate(anchors):

            def g(t):
                return x(t) + z(j, t)

            check(G, g)
            assert max(abs(y(t) - g(t)) for t in G if t != s) <= F(98, 1000)
            count += 1
    return count


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    print(grids(), refine())
