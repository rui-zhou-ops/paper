"""Post hoc direct enumeration of both conflicting support budgets, no branch pruning."""

from space19h_eval import (
    load,
    sub,
    paths,
    publish,
    json,
    Path,
    guard,
    threadpool_limits,
    sys,
)
from space19h_algo import IntegerProof, sq, accumulate, isqrt, combinations, width


def bands(y, h):
    P = IntegerProof(y, h)
    t = list(accumulate(h, initial=0))
    n = len(y)
    N = tuple(range(n))
    pairs = 0
    for i, j in combinations(N, 2):
        s = isqrt(sq(tuple(x - z for x, z in zip(P.y[i], P.y[j]))) * 10**12)
        pairs = max(pairs, (s - 30 * (t[j] - t[i]) * P.D) // (2 * P.D) + 1)
    a, b = sub(y, h, N)
    cache = {}

    def bounds(s, w):
        v = []
        for i in N:
            for K in combinations(range(i + 1, min(n, i + w)), s - 1):
                S = (i,) + K
                if S not in cache:
                    cache[S] = sub(y, h, S)
                v.append(cache[S])
        return max(l for l, u in v), max(u for l, u in v)

    p, q = bounds(3, 4)
    l, u = bounds(3, 5)
    r, s = bounds(4, 4)
    left = b - min(l, r)
    right = a - max(q, pairs)
    assert left < 10000 <= right
    return dict(
        left=left,
        right=right,
        count=len(cache),
        pairs=n * (n - 1) // 2,
        pass35=b - l,
        pass44=b - r,
        fail34=a - q,
        fail2=a - pairs,
    )


def main(root, dest, out):
    guard(dest)
    _, runs = load(dest)
    rows = []
    for p, _, _, y, h in paths(root):
        r = runs[3][p, 10000, "H2"]
        if width(r["S"]) > r["W"]:
            rows.append(bands(y, h))
    assert len(rows) == 2
    publish(
        [
            dict(
                n=len(rows),
                k=3,
                W=4,
                J=5,
                **{
                    k + "_um": f(v[k] for v in rows)
                    for k, f in [
                        ("left", max),
                        ("right", min),
                        ("pass35", max),
                        ("pass44", max),
                        ("fail34", min),
                        ("fail2", min),
                    ]
                },
                **{k: sum(v[k] for v in rows) for k in ["count", "pairs"]}
            )
        ],
        out,
        "conflict",
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
