"""Diagnostic only. Retain every paired point. No learned detector or ID changes."""

from functools import lru_cache
from space7_opt import load, read, guard, hashed, save, Path, sys, np, pd
from space7_bound import certify, norm
from space3_motion import DEV, HERE

PUBLIC = HERE / "results/space13"


def partition(n, ends, ok):
    # Input intervals [i,j). A reset is immediately before j.
    i = 0
    pieces = []
    blockers = []
    while i < n:
        if ok(i, n):
            pieces.append((i, n))
            break
        left = np.searchsorted(ends, i, side="right") - 1
        right = len(ends) - 1
        while left + 1 < right:
            mid = (left + right) // 2
            if ok(i, ends[mid]):
                left = mid
            else:
                right = mid
        if ends[left] <= i:
            raise ValueError("no allowed reset in an infeasible block")
        j = ends[left]
        assert ok(i, j) and not ok(i, ends[right])
        pieces.append((i, j))
        blockers.append((i, ends[right]))
        i = j
    # No two witnesses require the same allowed gap.
    eligible = [set(ends[(ends > a) & (ends < b)]) for a, b in blockers]
    claimed = set()
    for choices in eligible:
        assert choices and not claimed.intersection(choices)
        claimed.update(choices)
    assert len(pieces) == len(blockers) + 1
    return pieces, blockers


def selftest():
    from itertools import combinations

    rng = np.random.default_rng(2525)
    for n in range(2, 12):
        for _ in range(15):
            caps = np.maximum.accumulate([rng.integers(i + 1, n + 1) for i in range(n)])
            ends = np.r_[0, np.flatnonzero(rng.random(n - 1) < 0.7) + 1, n]

            def ok(i, j):
                return j <= caps[i]

            optimal = None
            for k in range(len(ends) - 1):
                if any(
                    all(ok(i, j) for i, j in zip((0,) + s, s + (n,)))
                    for s in combinations(ends[1:-1], k)
                ):
                    optimal = k
                    break
            try:
                got = len(partition(n, ends, ok)[1])
            except ValueError:
                got = None
            assert got == optimal


def compute(prior, risk, seven, out):
    guard(out)
    selftest()
    _, d = load(prior, risk)
    old = read(seven / "tight.csv").set_index("path")
    assert len(old) == 1141 and old.index.is_unique and (old.lb <= old.ub).all()
    assert (old.lb > 10).sum() == 27 and (old.lb > 20).sum() == 6
    rows = []
    logs = []
    for path, g in d.groupby("path"):
        prev = old.loc[path]
        n = len(g)
        assert n == prev.n and g.site.iloc[0] == prev.site
        y = g[["tx", "ty"]].to_numpy()
        t = (g.stamp.to_numpy() - g.stamp.iloc[0]) / 1e6
        diff = np.diff(g.obj.to_numpy()) != 0

        @lru_cache(None)
        def bounds(i, j):
            if i == 0 and j == n:
                return prev.lb, prev.ub
            for k in (4, 12, 30):
                l, u, *_ = certify(y[i:j], t[i:j], steps=k)
                if not any(l <= x < u for x in (10, 20)):
                    return l, u
            from space7_inner import inscribe

            alt = inscribe((prev.site, path, prev.mixed, y[i:j], t[i:j]))
            print(
                "inner refinement",
                path,
                i,
                j,
                alt["lower_in"],
                alt["upper_in"],
                flush=True,
            )
            return max(l, alt["lower_in"]), min(u, alt["upper_in"])

        for threshold in (10, 20):

            def ok(i, j):
                l, u = bounds(i, j)
                assert l > threshold or u <= threshold
                return u <= threshold

            pair = (norm(np.diff(y, axis=0)) - 30 * np.diff(t)) / 2
            mandatory = int((pair > threshold + 1e-7).sum())
            base = dict(
                site=prev.site,
                path=path,
                threshold=threshold,
                n=n,
                changes=int(diff.sum()),
                mandatory=mandatory,
            )
            for policy, ends in [
                ("any", np.arange(n + 1)),
                ("change", np.r_[0, np.flatnonzero(diff) + 1, n]),
            ]:
                pieces, blockers = partition(n, ends, ok)
                assert len(blockers) >= mandatory
                for group, items in [("feasible", pieces), ("infeasible", blockers)]:
                    for a, b in items:
                        l, u = bounds(a, b)
                        logs.append(
                            dict(
                                **base,
                                policy=policy,
                                role=group,
                                start=a,
                                end=b,
                                lower=l,
                                upper=u
                            )
                        )
                rows.append(
                    dict(
                        **base,
                        policy=policy,
                        cuts=len(blockers),
                        forced=int(bool(blockers)),
                        hi=max(bounds(*seg)[1] for seg in pieces),
                        lo=min((bounds(*seg)[0] for seg in blockers), default=np.nan)
                    )
                )
    d = pd.DataFrame(rows)
    save(out / "intervals.csv", pd.DataFrame(logs))
    save(out / "cuts.csv", d)
    v = d.pivot(index=["path", "threshold"], columns="policy", values="cuts")
    assert (v.change >= v["any"]).all()
    result = (
        d.groupby(["threshold", "policy", "site"])
        .agg(
            paths=("path", "size"),
            paired=("n", "sum"),
            changes=("changes", "sum"),
            mandatory=("mandatory", "sum"),
            forced=("forced", "sum"),
            cuts=("cuts", "sum"),
            most=("cuts", "max"),
            max_feasible=("hi", "max"),
            min_infeasible=("lo", "min"),
        )
        .reset_index()
    )
    save(PUBLIC / "cuts.csv", result)
    print(result.to_string(index=False))


if __name__ == "__main__":
    compute(*map(Path, sys.argv[1:]))
