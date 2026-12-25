"""Reconcile sparse upper witnesses with necessary disjoint sets at 1 mm."""

from space16_data import *
import space16_triples as tri
from itertools import combinations
from math import isqrt

tri.D = 10**6


def blocked(y, h, z):
    n = len(y)
    _, _, _, w = tri.bound(y, h, range(n))
    B, _ = stencils(np.array(h) / US, 30, 8)
    order = list(map(int, np.argsort(-norm(B.T @ w), kind="stable")))
    keep = order[: int(z.candidates)]
    base = set(range(n))
    needed = []
    for i in keep:
        l, u, _, _ = tri.bound(y, h, base - {i})
        if u <= z.lo - 1000:
            needed.append(i)
    assert len(needed) == z.essential_min == z.essential_max
    goal = 4 + (z.opt4_lo >= 1000) + (z.opt5_lo >= 1000)
    # Find a small subset that attains the upper bound, prioritizing dual weights.
    chosen = []
    for p in [6, 8, 12, 20, n]:
        pool = [i for i in order[:p] if i not in needed]
        for more in combinations(pool, goal - len(needed)):
            sel = needed + list(more)
            a, b, _, _ = tri.bound(y, h, sel)
            if z.hi - a < 1000:
                chosen = sel
                break
        if chosen:
            break
    assert chosen
    more = goal - len(needed)
    masks = []
    if more:

        def solve(K):
            l, u, x, _ = tri.bound(y, h, K)
            if u > z.lo - 1000:
                return None
            a = set(score(x, y, h, 30, 8, int(z.lo) - 1000, 10**6))
            assert a and not set(K) & a
            return a

        if more == 1:
            mask = solve(needed)
            assert mask
            masks = [mask]
        else:
            assert more == 2
            # Seek two disjoint violation sets. A feasible path for one set avoids the other.
            for seed in range(7):
                rng = np.random.default_rng(seed)
                take = set(needed)
                cols = order if seed == 0 else list(map(int, rng.permutation(n)))
                mask = solve(take)
                for i in cols:
                    if i in take:
                        continue
                    if i not in mask:
                        take.add(i)
                        continue
                    q = solve(take | {i})
                    if q is not None:
                        take.add(i)
                        mask = q
                other = solve(set(needed) | mask)
                if other is not None:
                    assert not mask & other
                    masks = [mask, other]
                    break
    return dict(
        kappa=goal,
        packs=len(masks) + len(needed),
        need=len(needed),
        extra=more,
        full=int(len(masks) == more),
        max_mask=max([len(s) for s in masks] + [1]),
    )


def any_pair(y, h, e):
    # Exact pair radius test: any two positions admit a straight-line witness.
    den = max(d for v in y for _, d in (float(z).as_integer_ratio() for z in v))
    Y = [(int(x * den) * US, int(z * den) * US) for x, z in y]
    times = [0] + list(map(int, np.cumsum(h)))
    for j, (x, z) in enumerate(Y):
        for i in range(j):
            u, v = Y[i]
            if (u - x) ** 2 + (v - z) ** 2 > (
                den * (30 * (times[j] - times[i]) + 2 * e)
            ) ** 2:
                return True
    return False


def main(root):
    b = root / "space17"
    d = (
        read(b / "support.csv")
        .set_index("path")
        .join(
            read(b / "essential.csv").set_index("path")[
                ["candidates", "essential_min", "essential_max"]
            ]
        )
    )
    rows = []
    for p, s, m, y, h in paths(root):
        z = d.loc[p]
        if z.opt3_lo >= 1000:
            out = blocked(y, h, z)
        else:
            assert z.opt3_hi < 1000
            k = 0
            if z.hi >= 1000:
                assert z.lo >= 1000
                a = any_pair(y, h, int(z.lo) - 1000)
                c = any_pair(y, h, int(z.hi) - 1000)
                assert a == c
                k = 2 if a else 3
            out = dict(kappa=k, packs=-1, need=-1, extra=-1, full=-1, max_mask=-1)
        rows.append(dict(path=p, site=s, mixed=m, **out))
    q = pd.DataFrame(rows)
    save(b / "packets.csv", q)
    print(q.groupby(["kappa", "packs", "need"]).size().to_dict(), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
