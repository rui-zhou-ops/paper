"""Post hoc simultaneous box perturbations, using componentwise rational bounds."""

from space19i_verify import T, F, check, equation, data, row, sparse_product
from math import isqrt, lcm
from pathlib import Path
from collections import Counter
import sys, json


def prepare(y, h, c):
    n = len(y)
    s = c["S"]
    a, b = (s[0], s[-1] + 1) if s else (0, 0)
    Y = data(y, h, a)
    if s:
        check(y, h, c)
        Z = c["Z"]
        outer = c["outer"]
        X = outer[:a] + [Z[i : i + 2] for i in range(0, 2 * (b - a), 2)] + outer[a:]
    else:
        X = [[t * T for t in p] for p in Y]
    inactive = []
    active = set(s)
    m = b - a
    for j in c.get("act", []):
        if m <= j < 2 * m - 1:
            active.add(n + a + j - m)
        elif j >= 2 * m - 1:
            active.add(2 * n - 1 + a + j - 2 * m + 1)
    for j in range(3 * n - 3):
        if j in active or (not s and j < n):
            continue
        A, y0, cap = row(Y, h, j)
        u = [abs(sum(t * X[i][l] for i, t in A) - v * T) for l, v in enumerate(y0)]
        D = lcm(*(v.denominator for v in u + [t for i, t in A] + [cap or 0]))
        inactive.append(
            (
                [(i - a, int(abs(t) * D)) for i, t in A],
                int(D * u[0]),
                int(D * u[1]),
                int((cap * D * T) ** 2) if cap else 0,
                D,
            )
        )

    def slack(e, r):
        for A, u, v, q, D in inactive:
            if s:
                x, y = (
                    sum(t * r[2 * i + l] for i, t in A if 0 <= i < m) for l in (0, 1)
                )
                if not q:
                    x += D * e
                    y += D * e
                    q = (Z[2 * m] - r[2 * m]) * T * D * D
            else:
                x = y = e * sum(t for _, t in A)
            if (u + x) ** 2 + (v + y) ** 2 >= q:
                return False
        return True

    if not s:
        return lambda e: slack(e, [])
    Q, _, fn = equation(Y[a:b], h[a : b - 1], c["act"])
    D = isqrt(Q)
    assert D * D == Q
    g, J = fn(Z)
    L = len(Z)
    H = Q * T * T
    B = c["B"]
    P = sparse_product(B, J)
    base = []
    for i, t in enumerate(B):
        P[i][i] -= H
        base.append(abs(sum(v * w for v, w in zip(t, g))))
    AB = [[abs(t) for t in row0] for row0 in B]
    EP = [[abs(t) for t in row0] for row0 in P]
    terms = []
    for k, j in enumerate(c["act"], 2 * m + 1):
        A, o, cap = row(Y[a:b], h[a : b - 1], j)
        u = sum(abs(sum(t * Z[2 * i + l] for i, t in A) - o[l] * T) for l in [0, 1])
        terms.append((k, [(i, int(abs(t) * D)) for i, t in A], int(u * D), cap is None))

    def test(e):
        assert e >= 0
        r = [0] * L
        for step in range(10):
            loss = [0] * L
            for k, A, u, pos in terms:
                t = D * e if pos else 0
                w = max(sum(v * r[2 * i + l] for i, v in A) for l in [0, 1])
                loss[k] = 2 * u * t + 2 * t * t + 4 * (w + t) * w
                v = Z[k] * t + r[k] * (2 * w + t)
                for i, z in A:
                    loss[2 * i] += v * z
                    loss[2 * i + 1] += v * z
            bound = [
                (
                    base[i]
                    + sum(a * v + b * p for a, v, b, p in zip(AB[i], loss, EP[i], r))
                )
                // H
                + 1
                for i in range(L)
            ]
            if all(t <= u for t, u in zip(bound, r)):
                return slack(e, r)
            r = [max(t * 2, u) for t, u in zip(bound, r)]
            if any(z <= v for z, v in zip(Z[2 * m :], r[2 * m :])):
                return False
        return False

    return test


def run(root, folder, out):
    from space19i_eval import sha, paths, publish, historical, groups, guard, pd

    guard(folder)
    f = folder / "exact/private_exact.jsonl"
    assert sha(f) == (f.parent / "exact.lock").read_text()
    dat = []
    for (p, _, _, y, h), q in zip(
        paths(root), map(json.loads, f.read_bytes().splitlines()), strict=True
    ):
        c = q["cert"]
        assert p == q["path"]
        test = prepare(y, h, c)
        P = next((j for j in range(3, 13) if test(T // 10**j)), 13)
        if P == 13:
            assert test(0)
        dat.append(dict(path=p, positive=bool(c["S"]), exponent=P))
    z = pd.DataFrame(dat).set_index("path")
    z.to_csv(folder / "private_stability.csv")
    d, _ = historical(root, root / "space19f")
    table = []
    for name, x in [
        *groups(d),
        ("positive", d.loc[z.positive]),
        ("zero", d.loc[~z.positive]),
    ]:
        e = z.loc[x.index]
        table.append(
            dict(
                group=name,
                n=len(e),
                **{f"e_{j}": (e.exponent <= j).sum() for j in range(3, 13)},
                unresolved=(e.exponent == 13).sum(),
            )
        )
    publish(table, out, "stability")


def testcases(file):
    for v in json.loads(file.read_bytes()):
        test = prepare(v["y"], v["h"], v["cert"])
        assert test(0) and test(T // 10**12)
        assert not test(10 * T)
    test = prepare([[0, 0], [0, 0], [0, 0]], [100000] * 2, dict(S=[]))
    assert test(T // 100) and not test(T // 50)
    print("Synthetic parameter checks passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    (testcases if len(sys.argv) == 2 else run)(*map(Path, sys.argv[1:]))
