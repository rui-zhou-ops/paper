"""Integer checker for a square active-set certificate. Standard library only."""

from math import lcm
from fractions import Fraction as F

T = 10**36
US = 10**6


def data(y, h, origin):
    assert len(y) == len(h) + 1 and all(type(t) is int and t > 0 for t in h)
    base = list(map(F, y[origin]))
    assert len(base) == 2
    return [tuple(F(x) - a for x, a in zip(p, base, strict=True)) for p in y]


def row(y, h, j):
    n = len(y)
    if j < n:
        return ((j, F(1)),), y[j], None
    if j < 2 * n - 1:
        i = j - n
        return ((i, F(-1)), (i + 1, F(1))), (0, 0), F(30 * h[i], US)
    i = j - 2 * n + 1
    l, r = h[i : i + 2]
    return (
        ((i, F(r, l + r)), (i + 1, F(-1)), (i + 2, F(l, l + r))),
        (0, 0),
        F(4 * l * r, US**2),
    )


def equation(y, h, act):
    n = len(y)
    d = 2 * n
    size = d + len(act) + 1
    assert act == sorted(set(act)) and 0 <= act[0] < n and act[-1] < 3 * n - 3
    spec = [row(y, h, j) for j in act]
    scale = 1
    for coeff, b, r in spec:
        for f in [v for i, v in coeff] + [*b, r or 0]:
            scale = lcm(scale, f.denominator)
    Q = scale * scale
    basis = []
    lip = [0] * size
    for k, (coeff, b, r) in enumerate(spec):
        a = [(i, int(v * scale)) for i, v in coeff]
        hh = sum(abs(v) for i, v in a)
        lip[d + 1 + k] = 4 * hh**2
        for i, v in a:
            for l in range(2):
                lip[2 * i + l] += 2 * abs(v) * hh
        basis.append(
            (
                a,
                [int(c * scale) * T for c in b],
                int(r * scale) * T if r is not None else None,
            )
        )

    def evaluate(Z, derivative=True):
        assert len(Z) == size and all(type(x) is int for x in Z)
        g = [0] * size
        if derivative:
            J = [[0] * size for i in range(size)]
        g[d] = -T * T * Q
        for k, (a, b, r) in enumerate(basis, d + 1):
            if r is None:
                g[d] += Z[k] * T * Q
                g[k] = -Z[d] * T * Q
                if derivative:
                    J[d][k] = T * Q
                    J[k][d] = -T * Q
            else:
                g[k] = -r * r
            for l in range(2):
                u = sum(c * Z[2 * i + l] for i, c in a) - b[l]
                g[k] += u * u
                for i, c in a:
                    ii = 2 * i + l
                    g[ii] += c * Z[k] * u
                    if derivative:
                        J[ii][k] = c * u
                        J[k][ii] = 2 * c * u
                        for j, v in a:
                            J[ii][2 * j + l] += c * v * Z[k]
        return (g, J) if derivative else g

    return Q, lip, evaluate


def sparse_product(B, J):
    n = len(B)
    res = [[0] * n for i in range(n)]
    for k, r in enumerate(J):
        nz = [(j, v) for j, v in enumerate(r) if v != 0]
        for i, t in enumerate(B):
            u = t[k]
            if u:
                a = res[i]
                for j, v in nz:
                    a[j] += u * v
    return res


def contraction(B, g, J, lip, Q):
    H = Q * T * T
    mat = sparse_product(B, J)
    a = b = c = 0
    for i, r in enumerate(B):
        a = max(a, abs(sum(x * v for x, v in zip(r, g))))
        mat[i][i] -= H
        b = max(b, sum(map(abs, mat[i])))
        c = max(c, sum(abs(x) * l for x, l in zip(r, lip)))
    return a, b, c, H


def strict(coeff, X, b, rad, e):
    u = [sum(c * X[i][l] for i, c in coeff) - v * T for l, v in enumerate(b)]
    h = sum(abs(c) * e[i] for i, c in coeff)
    return sum((abs(x) + h) ** 2 for x in u) < rad


def check(y, h, cert):
    S, act, Z, B, R, outer = [
        cert[k] for k in ("S", "act", "Z", "B", "radius", "outer")
    ]
    assert 2 <= len(S) and S == sorted(set(S)) and 0 <= S[0] < S[-1] < len(y)
    a, b = S[0], S[-1] + 1
    n = b - a
    d = 2 * n
    assert [i + a for i in act if i < n] == S
    Y = data(y, h, a)
    H = h[a : b - 1]
    Q, lip, fn = equation(Y[a:b], H, act)
    g, J = fn(Z)
    assert (
        type(R) is int
        and R > 0
        and len(B) == len(Z)
        and all(len(r) == len(Z) and all(type(x) is int for x in r) for r in B)
    )
    alpha, beta, gamma, U = contraction(B, g, J, lip, Q)
    assert alpha + R * (beta + R * gamma) < R * U
    assert min(Z[d:]) > R
    X = outer[:a] + [Z[2 * i : 2 * i + 2] for i in range(n)] + outer[a:]
    assert len(X) == len(y) and all(
        len(p) == 2 and all(type(x) is int for x in p) for p in X
    )
    err = [R if a <= i < b else 0 for i in range(len(y))]
    active = set(S)
    for j in act:
        if n <= j < 2 * n - 1:
            active.add(len(y) + a + j - n)
        if j >= 2 * n - 1:
            active.add(2 * len(y) - 1 + a + j - 2 * n + 1)
    assert len(active) == len(act)
    for j in range(3 * len(y) - 3):
        if j not in active:
            coeff, offset, rad = row(Y, h, j)
            bound = (Z[d] - R) * T if rad is None else (T * rad) ** 2
            assert strict(coeff, X, offset, bound, err)
    return len(S)


if __name__ == "__main__":
    import json, sys
    from pathlib import Path

    if not __debug__:
        raise ValueError("Enable assertions")
    samples = json.loads(Path(sys.argv[1]).read_text())
    for v in samples:
        assert check(v["y"], v["h"], v["cert"]) == v["size"]
    print("Verified", len(samples), "certificates")
