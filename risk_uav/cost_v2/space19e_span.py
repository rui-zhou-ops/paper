"""Post-lock intersection of the two optimality criteria on the original 113."""

from functools import lru_cache
from itertools import combinations
from space19e_eval import (
    readruns,
    sub,
    paths,
    cases,
    groups,
    guard,
    Path,
    sys,
    pd,
    threadpool_limits,
)
from space18_refine import solve as nano


def span(S):
    return max(S) - min(S) + 1 if S else 0


def detail(y, h, r, sets):
    k, W, n = int(r.k), int(r.window), len(y)
    assert 1 < k <= W == r.outer <= n
    count = fine = 0

    @lru_cache(None)
    def full():
        return nano(y, h, ())

    @lru_cache(None)
    def ok(S):
        nonlocal count, fine
        if S in sets.values():
            return True
        count += 1
        a, b = sub(y, h, S)
        if r.hi - a < 1000:
            return True
        if r.lo - b >= 1000:
            return False
        fine += 1
        L, U = full()
        a, b = nano(y, h, tuple(sorted(set(range(n)) - set(S))))
        if U - a < 10**6:
            return True
        if L - b >= 10**6:
            return False
        raise ArithmeticError("threshold unresolved")

    options = [S for S in sets.values() if len(S) == k]
    if not options:
        for S in sorted(combinations(sets["D7"], k), key=span):
            if ok(S):
                options.append(S)
                break
    assert options
    J = min(map(span, options))
    assert W <= J
    if r.need == k:
        assert J == W
    if J > W:
        # W=outer>1, so there is exactly one possible window of length W.
        a, b = 1, n
        while a < b:
            mid = (a + b) // 2
            if ok(tuple(range(mid))):
                b = mid
            else:
                a = mid + 1
        i = a - W
        assert i >= 0 and ok(tuple(range(i, a)))
        for T in combinations(range(i + 1, a - 1), k - 2):
            if ok((i,) + T + (a - 1,)):
                J = W
                break
    return dict(
        W=W,
        shorter15=int(sum(h) < 15000000),
        below_time_bound=int(sum(h) < (k - 1) * 15000000),
        Jupper=J,
        closed=int(J == W),
        queries=count,
        fine=fine,
        **{m + "W": int(span(S) == W) for m, S in sets.items()},
        **{m + "both": int(span(S) == W and len(S) == k) for m, S in sets.items()}
    )


def run(root, dest, out):
    guard(dest)
    tab = readruns(dest)[0]
    d = cases(root, root / "space19d")
    ans = {}
    pref = {}
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        k = int(r.k)
        sa, sb = [tab[p, m]["events"]["1000"]["size"] for m in ("A1", "A2")]
        if sa > k:
            assert sb <= sa
            if sb == k:
                ok = True
            else:
                (trial,) = [s for s in tab[p, "A2"]["trials"] if s[0] == k]
                _, _, lower, upper, _ = trial
                ok = (
                    True
                    if r.hi - lower < 1000
                    else False if r.lo - upper >= 1000 else None
                )
            pref[p] = dict(
                A1_over=1,
                A2_over=int(sb > k),
                bad_order=int(ok is False),
                A1_missed=int(ok is True),
                A2_missed=int(sb > k and ok is True),
                unresolved=int(ok is None),
            )
        if not r.hard:
            continue
        sets = {
            m: tuple(tab[p, m]["events"]["1000"]["S"]) for m in ("A1", "A2", "D7", "B1")
        }
        assert all(len(S) >= r.k and span(S) >= r.window for S in sets.values())
        ans[p] = detail(y, h, r, sets)
    z = pd.DataFrame.from_dict(ans, orient="index")
    assert len(z) == 113
    rows = []
    for g, x in groups(d):
        if g not in ("hard", "fixed", "pack", "hard4", "hard56"):
            continue
        q = z.loc[x.index]
        rows.append(
            dict(
                group=g,
                count=len(q),
                k_sum=x.k.sum(),
                min_W=q.W.min(),
                median_W=q.W.median(),
                max_W=q.W.max(),
                W_eq_k=(q.W == x.k).sum(),
                **q.sum().to_dict()
            )
        )
    pd.DataFrame(rows).to_csv(out / "span.csv", index=False, lineterminator="\n")
    assert len(pref) == 12
    q = pd.DataFrame.from_dict(pref, orient="index")
    pd.DataFrame(
        [
            dict(
                group=g,
                count=len(x),
                **q.loc[q.index.intersection(x.index)].sum().to_dict()
            )
            for g, x in groups(d)
        ]
    ).to_csv(out / "prefix.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        run(*map(Path, sys.argv[1:]))
