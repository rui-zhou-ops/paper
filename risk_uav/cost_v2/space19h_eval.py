"""Audit after both receipt locks. No historical inputs in selection or extension."""

from space19g_eval import (
    historical,
    publish,
    sub,
    paths,
    groups,
    time_stats,
    pd,
    np,
    history,
    read,
    sha,
    json,
    sys,
    Path,
    width,
    guard,
    threadpool_limits,
)
from space19h_bench import METHODS, STEPS, sig
from collections import Counter


def load(dest):
    f = dest / "private_exact.jsonl"
    assert sha(f) == (dest / "exact.lock").read_text()
    exact = {a["path"]: a for a in map(json.loads, f.read_bytes().splitlines())}
    assert len(exact) == 1141
    dest = dest / "bench"
    lock = json.loads((dest / "lock.json").read_bytes())
    runs = []
    for i in range(4):
        f = dest / f"private_{i}.jsonl"
        assert sha(f) == lock["files"][str(i)]
        batch = {}
        for a in map(json.loads, f.read_bytes().splitlines()):
            key = (a["path"], a["tol"], a["m"])
            assert key not in batch
            batch[key] = a["z"]
            if 0 < i < 3:
                assert sig(batch[key]) == sig(runs[0][key])
        assert len(batch) == 1141 * (6 if i < 3 else 4)
        runs.append(batch)
    return exact, runs


def check(root, dest):
    exact, runs = load(dest)
    d, _ = historical(root, root / "space19f")
    truth = history(root / "space19f/extra")[0]
    past, extra, g = read(root / "space19g")
    counts = []
    vals = []
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        n = len(y)
        assert (n, site, mix) == (r.n, r.site, r.mixed)
        k, W = int(r.k), int(g.at[p, "W"])
        b = truth[p, "F3"]
        assert b["complete"] and b["W"] == W and min(map(width, b["sols"])) == W
        a = exact[p]
        assert set(a["must"]) <= set(a["S"])
        lower = max(k, a["lower"])
        upper = len(a["S"])
        if r.exact:
            upper = min(upper, 0 if a["zero"] else (2 if r.route == "pair" else 3))
        else:
            lower = max(lower, 4 if a["strict"] or r.E3hi < r.lo else 3)
        assert lower <= upper <= n
        counts.append(
            dict(
                path=p,
                lower=lower,
                upper=upper,
                zero=a["zero"],
                strict=a["strict"],
                must=len(a["must"]),
                tested=a["tested"],
                proof=len(a["S"]) < n and not a["zero"],
                old3=r.E3hi < r.lo,
                closed=lower == upper,
                more=lower > k,
                at3=upper <= 3,
                over3=lower > 3,
                n=n,
            )
        )
        full = tuple(range(n))
        lo, hi = int(r.lo) * 1000, int(r.hi) * 1000
        memo = {full: (lo, hi), (): (0, 0)}
        for t in [1000, 10000, 100000]:
            ref = None
            for m in METHODS if t == 1000 else ["H2", "H3"]:
                z = runs[0 if t == 1000 else 3][p, t, m]
                S = tuple(z["S"])
                assert S == tuple(sorted(set(S))) and set(S) <= set(full)
                if m.startswith("G"):
                    q = (past if m == "G4" else extra)[0][p, m]["1000"]
                    assert (list(S), z["L"], z["U"]) == (
                        q["S"],
                        q["L"] * 1000,
                        q["U"] * 1000,
                    )
                gap = z["U"] - z["L"]
                assert 0 <= gap < t * 1000 and z["L"] <= hi and z["U"] >= lo
                j = width(S)
                if t == 1000:
                    assert len(S) >= k and j >= W
                    if len(S) == k:
                        assert list(S) in b["sols"]
                if z["complete"]:
                    assert len(S) <= z["W"] <= j
                    cur = (len(S), z["W"], j)
                    if t == 1000:
                        assert cur == (k, W, W)
                    if m == "H1":
                        assert sorted(z["sols"]) == sorted(b["sols"])
                    if ref is not None:
                        assert ref == cur
                    ref = cur
                if S not in memo:
                    l, u = sub(y, h, S)
                    memo[S] = 1000 * l, 1000 * u
                l, u = memo[S]
                assert l <= hi and u >= z["L"]
                low, high = (
                    (max(0, lo - u), min(gap, hi - max(l, z["L"])))
                    if S != full
                    else (0, 0)
                )
                assert 0 <= low <= high < t * 1000
                vals.append(
                    dict(
                        path=p,
                        tol=t,
                        method=m,
                        size=len(S),
                        span=j,
                        elapsed=sum(h[S[0] : S[-1]]) if S else 0,
                        low=low,
                        high=high,
                        cert=gap,
                        at_k=len(S) == k,
                        at_W=j == W,
                        both=len(S) == k and j == W,
                        conflict=z["complete"] and j > z["W"],
                        **{
                            l: z.get(l, 0)
                            for l in [
                                "complete",
                                "route",
                                "W",
                                "init_size",
                                "init_width",
                                "calls",
                                "cones",
                                "fine",
                                "pairs",
                                "fallback",
                                "cuts",
                                "init_cones",
                            ]
                            + [s + "_queries" for s in STEPS]
                        },
                    )
                )
    return d, pd.DataFrame(counts).set_index("path"), pd.DataFrame(vals), runs


def main(root, dest, out):
    guard(dest)
    d, a, v, runs = check(root, dest)
    assert len(v) == 11410 and len(a) == 1141
    v.to_csv(dest / "private_evaluation.csv", index=False)
    a.to_csv(dest / "private_summary.csv")
    measure = []
    speed = []
    steps = []
    edges = []
    bounds = []
    dist = []
    for name, x in groups(d):
        ids = x.index
        e = a.loc[ids]
        bounds.append(
            dict(
                group=name,
                n=len(e),
                **{
                    k: e[k].sum()
                    for k in [
                        "zero",
                        "strict",
                        "proof",
                        "must",
                        "tested",
                        "old3",
                        "closed",
                        "more",
                        "at3",
                        "over3",
                    ]
                },
                open3=((e.lower <= 3) & (e.upper > 3)).sum(),
                open_count=(~e.closed).sum(),
                lower_total=e.lower.sum(),
                upper_total=e.upper.sum(),
                trivial=((e.upper == e.n) & ~e.closed).sum(),
            )
        )
        for (l, u), count in Counter(
            zip(e.lower, np.where(e.upper > 10, 11, e.upper))
        ).items():
            dist.append(dict(group=name, lower=l, upper_or_11plus=u, n=count))

        def ns(m, field="ns"):
            return np.array(
                [[r[p, 1000, m].get(field, 0) for p in ids] for r in runs[:3]]
            )

        for m in METHODS:
            times = ns(m)
            for other in ["G4", "H1", "H2"] if m[0] == "H" else ["G4"]:
                if other != m:
                    speed.append(
                        dict(
                            group=name,
                            method=m,
                            ref=other,
                            n=len(x),
                            **time_stats(times, ns(other)),
                            ref_s=np.median(ns(other).sum(axis=1)) / 1e9,
                        )
                    )
            if m.startswith("H"):
                rows = v[(v.tol == 1000) & (v.method == m)].set_index("path").loc[ids]
                for stage in STEPS:
                    s = ns(m, stage + "_ns")
                    steps.append(
                        dict(
                            group=name,
                            method=m,
                            stage=stage,
                            n=len(x),
                            paths=(s[0] > 0).sum(),
                            queries=rows[stage + "_queries"].sum(),
                            median_s=np.median(s.sum(axis=1)) / 1e9,
                        )
                    )
                for route, rr in rows.groupby("route"):
                    rt = times[:, rows.index.isin(rr.index)]
                    edges.append(
                        dict(
                            group=name,
                            method=m,
                            route=route,
                            n=len(rr),
                            calls=rr.calls.sum(),
                            cones=rr.cones.sum(),
                            worst=rr.calls.max(),
                            median_s=np.median(rt.sum(axis=1)) / 1e9,
                        )
                    )
        for (t, m), u in v[v.path.isin(ids)].groupby(["tol", "method"]):
            assert len(u) == len(x)
            timed = t == 1000
            H = m[0] == "H"
            s = time_stats(ns(m), None) if timed else {}
            measure.append(
                dict(
                    group=name,
                    tol_um=t,
                    method=m,
                    n=len(x),
                    size=u["size"].sum(),
                    span=u.span.sum(),
                    duration_s=u.elapsed.sum() / 1e6,
                    at_k=u.at_k.sum() if timed else None,
                    at_W=u.at_W.sum() if timed else None,
                    both=u.both.sum() if timed else None,
                    complete=u.complete.sum() if H else None,
                    W=u.W.sum() if H and u.complete.all() else None,
                    J_gt_W=u.conflict.sum() if H else None,
                    mean_lo_um=u.low.mean() / 1000,
                    mean_hi_um=u.high.mean() / 1000,
                    max_lo_um=u.low.max() / 1000,
                    max_hi_um=u.high.max() / 1000,
                    max_bound_um=u.cert.max() / 1000,
                    mean_bound_um=u.cert.mean() / 1000,
                    max_calls=u.calls.max() if H else None,
                    **{
                        k: u[k].sum() if H else None
                        for k in [
                            "init_size",
                            "init_width",
                            "calls",
                            "cones",
                            "fine",
                            "pairs",
                            "fallback",
                            "cuts",
                            "init_cones",
                        ]
                    },
                    **s,
                )
            )
    for table, name in [
        (measure, "method"),
        (bounds, "exact"),
        (dist, "ranges"),
        (edges, "routes"),
        (steps, "steps"),
        (speed, "timing"),
    ]:
        publish(table, out, name)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
