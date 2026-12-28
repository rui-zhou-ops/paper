"""Independent rational audit. Build a new Jacobian by differentiating unscaled velocity
and midpoint velocity differences, with one scalar conversion per row. No solver import."""

from fractions import Fraction as F
from math import lcm
from pathlib import Path
import sys, json, hashlib


def rows(n, h):
    dt = [F(t, 10**6) for t in h]
    for i in range(n):
        yield {i: F(1)}, None, F(1)
    for i, t in enumerate(dt):
        yield {i: -1 / t, i + 1: 1 / t}, F(30), t
    for i, (a, b) in enumerate(zip(dt, dt[1:])):
        k = 2 / (a + b)
        yield {i: k / a, i + 1: -k * (1 / a + 1 / b), i + 2: k / b}, F(8), a * b / 2


def audit(y, h, C):
    assert len(h) == len(y) - 1 and min(h, default=1) > 0
    y = [list(map(F, p)) for p in y]
    if not C["S"]:
        for a, b, u in rows(len(y), h):
            if b:
                assert (
                    sum(sum(t * y[j][l] for j, t in a.items()) ** 2 for l in [0, 1])
                    <= b * b
                )
        return 0
    T = 10**36
    R = F(C["radius"], T)
    assert R > 0
    first = min(C["S"])
    n = max(C["S"]) - first + 1
    e = 2 * n
    active = C["act"]
    Z = [F(t, T) for t in C["Z"]]
    B = C["B"]
    d = len(Z)
    assert d == e + 1 + len(active) and all(len(b) == d for b in B) and len(B) == d
    assert min(Z[e:]) > R and sorted(set(active)) == active
    assert sorted(set(C["S"])) == C["S"] == [first + i for i in active if i < n]
    x = [[F(q, T) for q in p] for p in C["outer"]]
    x[first:first] = [Z[2 * i : 2 * i + 2] for i in range(n)]
    x = [[v + w for v, w in zip(p, y[first])] for p in x]
    assert len(y) == len(x)
    coeff = {}
    for j, (a, b, u) in enumerate(rows(n, h[first : first + n - 1])):
        if j in active:
            coeff[(bool(b), tuple(i + first for i in a))] = e + 1 + active.index(j)
    assert len(coeff) == len(active)
    f = [F(0) for _ in Z]
    f[e] = F(-1)
    J = [{} for _ in Z]
    lips = [F(0) for _ in Z]
    seen = set()

    def add(i, j, t):
        J[i][j] = J[i].get(j, F(0)) + t

    for a, b, u in rows(len(y), h):
        g = [
            sum(t * (x[i][l] - (0 if b else y[i][l])) for i, t in a.items())
            for l in (0, 1)
        ]
        k = coeff.get((bool(b), tuple(a)))
        if k is None:
            err = R * sum(abs(t) for i, t in a.items() if first <= i < first + n)
            assert sum((abs(v) + err) ** 2 for v in g) < (b * b if b else Z[e] - R)
            continue
        seen.add(k)
        u2 = u * u
        f[k] = u2 * (sum(t**2 for t in g) - (b * b if b else Z[e]))
        if b is None:
            f[e] += Z[k]
            add(e, k, 1)
            add(k, e, -1)
        for l in (0, 1):
            for i, t in a.items():
                j = (i - first) * 2 + l
                w = u2 * t * g[l]
                f[j] += Z[k] * w
                add(k, j, 2 * w)
                add(j, k, w)
                for ii, tt in a.items():
                    H = u2 * t * tt
                    add(j, (ii - first) * 2 + l, Z[k] * H)
                    lips[j] += 2 * abs(H)
                    lips[k] += 2 * abs(H)
    assert len(seen) == len(active)
    # Row-wise interval norm of the fixed point map. Each row uses its own budget.
    L = lcm(
        *(t.denominator for t in f + lips + [R] + [q for r in J for q in r.values()])
    )
    b0 = [int(t * L) for t in f]
    A = [[(j, int(t * L)) for j, t in row.items()] for row in J]
    bounds = [int(t * L) for t in lips]
    for i, vector in enumerate(B):
        res = [0] * d
        res[i] = T * L
        grad = 0
        for k, t in enumerate(vector):
            grad += abs(t) * bounds[k]
            for j, v in A[k]:
                res[j] -= t * v
        eta = abs(sum(t * v for t, v in zip(vector, b0)))
        assert eta + R * (sum(map(abs, res)) + R * grad) < R * T * L
    return len(C["S"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if len(sys.argv) == 2:
        for r in json.loads(Path(sys.argv[1]).read_bytes()):
            assert audit(r["y"], r["h"], r["cert"]) == r["size"]
        print("Synthetic audit passed")
    else:
        from space16_data import paths
        from collections import Counter

        root, folder = map(Path, sys.argv[1:])
        f = folder / "private_exact.jsonl"
        assert (
            hashlib.sha256(f.read_bytes()).hexdigest()
            == (folder / "exact.lock").read_text()
        )
        counts = Counter()
        for (p, _, _, y, h), r in zip(
            paths(root), map(json.loads, f.read_bytes().splitlines()), strict=True
        ):
            assert p == r["path"]
            counts[audit(y, h, r["cert"])] += 1
        print(counts)
