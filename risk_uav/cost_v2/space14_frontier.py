"""Post hoc SPD development diagnostics. Only aggregate endpoints leave the computer."""

from functools import lru_cache
from space7_finish import (
    feasible,
    incidence,
    load,
    inputs,
    Path,
    sys,
    np,
    read,
    save,
    guard,
    pd,
)
from space7_bound import certify
from space14_prefix import reach
from space3_motion import HERE, DEV
from space14_bounds import P


def test_curve(y, t, T, c, m):
    n = len(y)
    M = incidence(y, t, T)
    edges = set(tuple(map(int, M[i].indices)) for i in range(M.shape[0]))
    original = len(edges)
    tries = 0

    @lru_cache(None)
    def check(i, j, z):
        nonlocal tries
        tries += 1
        keep = np.array([p for p in range(i, j) if p not in z], int)
        if len(keep) <= 1:
            return True, None
        if not z:
            lo, hi, *_ = certify(y[i:j], t[i:j], steps=5)
            if hi <= T - 1e-8:
                return True, None
        for facets in (8, 32, 128):
            sol = feasible(y[i:j], t[i:j], T, [p - i for p in z], facets)
            if sol is not None:
                return True, None

        def conflict(q):
            lo, *_ = certify(y[q], t[q], steps=8)
            return lo > T + 1e-6

        if not conflict(keep):
            return False, None
        # Extract a small subset for which the dual still proves impossibility.
        q = keep.copy()
        block = len(q) // 2
        while block:
            i = 0
            while i < len(q):
                r = np.r_[q[:i], q[i + block :]]
                if len(r) > 1 and conflict(r):
                    q = r
                else:
                    i += block
            block //= 2
        assert conflict(q)
        return False, tuple(map(int, q))

    hi = [m] * c + [0]
    lo = [m] + [(c - k + 1) // 2 for k in range(1, c + 1)]
    base = lo.copy()
    for step in range(50):
        plans = reach(n, edges, c, m)
        add = set()
        for k, plan in enumerate(plans):
            assert plan is not None
            score, parts = plan
            assert score <= hi[k]
            lo[k] = max(lo[k], score)
            if step == 0:
                base[k] = lo[k]
            if lo[k] == hi[k]:
                continue
            assert len(parts) <= k + 1 and sum(len(p[2]) for p in parts) <= score
            ok = True
            for p in parts:
                passed, extra = check(*p)
                ok &= passed
                if extra is not None:
                    assert extra not in edges
                    add.add(extra)
            if ok:
                hi[k] = min(hi[k], score)
        hi = list(map(int, np.minimum.accumulate(hi)))
        assert all(a <= b for a, b in zip(lo, hi))
        if not add:
            break
        edges.update(add)
    checks = [dict(k=k, lower=lo[k], upper=hi[k], simple=base[k]) for k in range(c + 1)]
    info = dict(
        initial=original, added=len(edges) - original, rounds=step + 1, tried=tries
    )
    check.cache_clear()
    return checks, info


def run(prior, risk, seven, thirteen, out):
    guard(out)
    _, u = load(prior, risk)
    paths = {g[1]: g[3:] for g in inputs(u)}
    a = read(thirteen / "cuts.csv")
    a = a[(a.policy == "any") & (a.cuts > 0)]
    b = read(seven / "final.csv")
    assert set(a.site) <= set(DEV) and (b.lb == b.ub).all()
    d = a.merge(b[["site", "path", "threshold", "n", "lb"]], validate="one_to_one")
    assert len(d) == len(a) == len(b) == 33
    data = []
    audits = []
    for r in d.itertuples():
        y, t = paths[r.path]
        assert r.n == len(y)
        result, info = test_curve(y, t, r.threshold, r.cuts, r.lb)
        print(
            r.path,
            r.threshold,
            info,
            [(p["lower"], p["upper"]) for p in result],
            flush=True,
        )
        meta = dict(path=r.path, threshold=r.threshold, site=r.site)
        data.extend(dict(**meta, **q) for q in result)
        audits.append(dict(**meta, **info))
    save(out / "full.csv", pd.DataFrame(data))
    save(out / "audit.csv", pd.DataFrame(audits))
    x = pd.DataFrame(data)
    g = (
        pd.DataFrame(audits)
        .groupby("threshold")
        .agg({"initial": "sum", "added": "sum", "tried": "sum", "rounds": "max"})
        .reset_index()
    )
    save(P / "work.csv", g)
    # Preserve multiplicities of identical numerical profiles only.
    profiles = []
    for (T, _), f in x.groupby(["threshold", "path"]):

        def enc(k):
            return " ".join(str(x) for x in f[k])

        profiles.append(
            dict(
                threshold=T,
                simple=enc("simple"),
                lower=enc("lower"),
                upper=enc("upper"),
            )
        )
    w = pd.DataFrame(profiles).value_counts(sort=False).rename("paths").reset_index()
    save(P / "profiles.csv", w)
    print(w.to_string(index=False))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
