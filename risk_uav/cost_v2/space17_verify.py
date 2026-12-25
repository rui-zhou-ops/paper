"""Proof checker for synthetic positive-margin obstructions. Uses integers only."""

from pathlib import Path
from itertools import combinations
from math import isqrt
import json

P = Path(__file__).resolve().parent / "results/space17"
S = 10**9


def sub(x, y):
    return [a - b for a, b in zip(x, y)]


def sq(x):
    return sum(q * q for q in x)


def up(x):
    return isqrt(sq(x)) + 1


def verify(d):
    n, r, t = d["n"], d["r"], d["t"]
    y, w, X = d["y"], d["w"], d["X"]
    assert all(
        len(p) == 2 and all(type(v) == int for v in p)
        for p in y + w + [p for row in X for p in row]
    )
    assert len(y) == n and len(w) == 2 * n - 3
    cyc = d["kind"] == "cyclic"
    if cyc:
        assert r == n - 1
        m = 2 * r
        req = [
            s
            for s in combinations(range(m), r)
            if s <= tuple(sorted((-i) % m for i in s))
        ]
        assert len(req) == len(X)
    else:
        a = d["anchors"]
        assert len(set(a)) == len(a) == r + 1 and min(a) >= 0 and max(a) < n
        req = [sorted(set(range(n)) - {i}) for i in a]
        assert len(X) == r + 1
    for row, index in zip(X, req):
        assert len(row) == (2 * r if cyc else n)
        v = [sub(b, a) for a, b in zip(row, row[1:] + (row[:1] if cyc else []))]
        assert max(map(sq, v)) <= (3 * S) ** 2
        assert (
            max(sq(sub(a, b)) for a, b in zip(v, v[1:] + (v[:1] if cyc else [])))
            <= (8 * S // 100) ** 2
        )
        if cyc:
            assert max(map(sq, v)) <= (4 * r * S // 100) ** 2
        assert all(
            sq(sub(row[i], y[min(i, m - i) if cyc else i])) <= (t * S) ** 2
            for i in index
        )
    # Independently expand the dual functional. Require strict separation from the relaxed disks.
    g = [[0, 0] for i in y]
    for rows, c in [(w[: n - 1], [-1, 1]), (w[n - 1 :], [1, -2, 1])]:
        for i, p in enumerate(rows):
            for j, z in enumerate(c):
                for k in (0, 1):
                    g[i + j][k] += p[k] * z
    assert all(sum(p[k] for p in g) == 0 for k in (0, 1))
    left = sum(x * z for a, b in zip(g, y) for x, z in zip(a, b))
    # Enclose square roots conservatively. Distance units are 10^-9 m.
    right = S * 3 * sum(map(up, w[: n - 1])) + 8 * S // 100 * sum(map(up, w[n - 1 :]))
    norm = sum(map(up, g))
    floor = (left - right - 1) // norm - t * S
    assert floor > 0 and floor == d.get("strict_nm", floor)
    if cyc:
        assert not any(sq(v) for v in w[: n - 1])
        assert floor >= 12800000
    return floor


def bounds(cases, n=100):
    out = []
    for t in [10, 20]:
        for r in [2, 3, 4, 5]:
            for cm in (1, 10, 50, 100):
                width = r
                if r == 5:
                    width = max(
                        r, max(m + 1 for m in range(1, 100) if 2 * (m * m // 4) <= cm)
                    )
                upper = (n - 1) // width
                if r == 2 or cm == 1:
                    lo = upper
                    span = r
                else:
                    span = min(
                        z["n"] - 1
                        for z in cases
                        if z["t"] == t
                        and z["kind"] == "isolated"
                        and z["r"] >= r
                        and z["strict_nm"] >= cm * 10**7
                    )
                    lo = n // (span + 1)
                assert 0 < lo <= upper
                out.append(
                    dict(
                        t=t,
                        r=r,
                        cm=cm,
                        n=n,
                        span=span,
                        width=width,
                        lower=lo,
                        upper=upper,
                    )
                )
    return out


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    rows = json.loads((P / "witnesses.json").read_bytes())
    for z in rows:
        assert z["strict_nm"] == verify(z)
    assert {(a["r"], a["t"]) for a in rows if a["kind"] == "cyclic"} == {
        (r, t) for t in (10, 20) for r in (3, 4, 5)
    }
    b = bounds(rows)
    print(
        "rational synthetic witnesses",
        len(rows),
        "periodic subset paths",
        sum(len(r["X"]) for r in rows if r["kind"] == "cyclic"),
        "tight grid rows",
        sum(x["lower"] == x["upper"] for x in b),
    )
    return b


if __name__ == "__main__":
    check()
