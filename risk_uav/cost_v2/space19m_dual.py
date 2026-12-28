"""Exact rational toy polytopes. Enumerating vertices is for these small tests only."""

from fractions import Fraction as Q
from itertools import combinations, product


def vertices(A, rhs):
    """All basic feasible points of Az=rhs, z>=0. Redundant equations allowed."""
    n = len(A[0])
    for d in range(1, min(len(A), n) + 1):
        for cols in combinations(range(n), d):
            B = [
                [Q(row[i]) for i in cols] + [Q(r)]
                for row, r in zip(A, rhs, strict=True)
            ]
            for j in range(d):
                p = next((i for i in range(j, len(B)) if B[i][j]), None)
                if p is None:
                    break
                B[p], B[j] = B[j], B[p]
                B[j] = [t / B[j][j] for t in B[j]]
                for i in range(len(B)):
                    if i != j and B[i][j]:
                        B[i] = [v - B[i][j] * t for v, t in zip(B[i], B[j])]
            else:
                if any(b[-1] for b in B[d:]) or any(b[-1] <= 0 for b in B[:d]):
                    continue
                z = [Q(0)] * n
                for i, b in zip(cols, B[:d]):
                    z[i] = b[-1]
                assert all(dot(row, z) == r for row, r in zip(A, rhs))
                yield tuple(z)


def dot(u, v):
    return sum(a * b for a, b in zip(u, v, strict=True))


def finite(A, rhs, D):
    """Test J via LP maxima. Enumerating vertices is an exact, small LP oracle here."""
    A = A[:]
    rhs = rhs[:]
    imposed = set()
    history = []
    while True:
        vs = set(vertices(A, rhs))
        if not vs:
            return None, history
        allowed = {i for i in range(len(D)) if max(v[i] for v in vs) > 0}
        add = set(range(len(D))) - allowed - imposed
        history.append((len(vs), tuple(sorted(allowed))))
        if not add:
            z = tuple(sum(w) / len(vs) for w in zip(*vs))
            assert all(z[i] > 0 or dot(d, z) == 0 for i, d in enumerate(D))
            return z, history
        for i in sorted(add):
            A.append(D[i])
            rhs.append(0)
        imposed.update(add)


def system(x, y):
    """Scalar example in mm, displacement and unscaled second-difference rows."""
    n = len(x)
    R = []
    for step, bound, terms in [(1, 3000, (-1, 1)), (2, 80, (1, -2, 1))]:
        for i in range(n - step):
            row = [0] * i + list(terms) + [0] * (n - step - i - 1)
            v = dot(row, x)
            assert abs(v) <= bound
            if abs(v) == bound:
                R.append((i + step - 1, [a * (1 if v > 0 else -1) for a in row]))
    E = max(abs(a - b) for a, b in zip(x, y))
    assert E > 0
    A = [[1] * n + [0] * len(R)]
    D = []
    for i, (a, b) in enumerate(zip(x, y)):
        A.append(
            [(a - b if i == j else 0) for j in range(n)] + [E * r[i] for _, r in R]
        )
        if abs(a - b) < E:
            A.append([int(i == j) for j in range(n)] + [0] * len(R))
        D.append([0] * n + [(k - i) * r[i] for k, r in R])
    return A, [1] + [0] * (len(A) - 1), D


def selection():
    A, r, D = system([0, 3000, 5920], [-10, 3010, 5910])
    vs = sorted(vertices(A, r))
    assert len(vs) == 2
    assert vs[0] == (Q(1, 4), Q(1, 2), Q(1, 4), 0, Q(1, 4))
    assert vs[1] == (Q(1, 2), Q(1, 2), 0, Q(1, 2), 0)

    def J(t):
        z = [t * u + (1 - t) * v for u, v in zip(*vs)]
        assert all(z[i] or not dot(d, z) for i, d in enumerate(D))
        exact = sum(dot(d, z) ** 2 / z[i] for i, d in enumerate(D) if z[i])
        assert exact == t / (2 * (2 - t)) + (1 - t) ** 2 / 2
        assert z[3] + 2 * z[4] == Q(1, 2)
        return exact

    assert J(Q(0)) == J(Q(1)) == Q(1, 2) > J(Q(1, 2))
    a, b = Q(0), Q(1)
    for _ in range(80):
        t = (a + b) / 2
        if (2 - t) ** 2 * (1 - t) > 1:
            a = t
        else:
            b = t
    assert (2 - a) ** 2 * (1 - a) > 1 > (2 - b) ** 2 * (1 - b)
    print(
        "optimizer bracket (integer numerators, denominator 2^80)",
        int(a * 2**80),
        int(b * 2**80),
        "objective at left",
        float(J(a)),
    )
    z, h = finite(*system([0, 3000, 6000, 9000], [-10, 3010, 6000, 9010]))
    assert z is not None and h == [(2, (0, 1, 3)), (1, (0, 1)), (1, (0, 1))]
    z, h = finite(*system([0, 3000, 6000], [-10, 3000, 6010]))
    assert z is None and h == [(1, (0, 2))]
    print("boundary-only and no finite direction verified")


def separation():
    # units in quarters of a millimetre
    total = 0
    for m in range(1, 7):
        for mask in product([0, 1], repeat=m):
            y = [0, 196, 0, -196, 0, 0, 0, 0, 0]
            x = [24, 172, 0, -172, -24, 0, 0, 0, 0]
            where = []
            for bit in mask:
                if bit:
                    where.append(len(x))
                x.extend([19, 177, 19, 0, 0, 0, 0])
                y.extend([-4, 200 if bit else 176, -4, 0, 0, 0, 0])

            def dd(v):
                return [p - 2 * q + r for p, q, r in zip(v, v[1:], v[2:])]

            assert max(map(abs, y)) <= 200
            assert [i for i, v in enumerate(dd(x)) if abs(v) >= 320] == [0, 2]
            assert dd(x)[:3] == [-320, 0, 320]
            assert [
                (i, a - b) for i, (a, b) in enumerate(zip(y, x)) if abs(a - b) >= 24
            ] == [(0, -24), (1, 24), (3, -24), (4, 24)]
            assert dd(y)[2] - dd(y)[0] - 640 == 6 * 24
            assert [i for i, v in enumerate(dd(y)) if abs(v) > 320 + 4 * 20] == where
            for i in where:
                assert abs(dd(y)[i]) == 408
            if not where:
                # Explicit feasible witness at 5 mm on every 4-window.
                for j in range(len(y) - 3):
                    w = y[j : j + 4]
                    d = dd(w)
                    if max(map(abs, d)) > 320:
                        i = max(range(2), key=lambda k: abs(d[k]))
                        u = 18 if d[i] < 0 else -18
                        w = w[:]
                        w[i] += u
                        w[i + 1] -= u
                        w[i + 2] += u
                    assert (
                        max(map(abs, dd(w))) <= 320
                        and max(abs(a - b) for a, b in zip(y[j : j + 4], w)) <= 20
                    )
                    total += 1
    print("126 remote patterns and", total, "disabled four-windows")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    selection()
    separation()
