"""Evaluate AFTER all three locks. Publish group summaries only."""

from space19f_eval import (
    verify as historical,
    publish,
    sub,
    paths,
    groups,
    time_stats,
    pd,
    np,
    LEVELS,
)
from space19f_audit import extra as history
from space19g_prove import (
    receipts,
    METHODS,
    sha,
    json,
    sys,
    Path,
    width,
    guard,
    threadpool_limits,
)
from space19g_extra import EXTRA


def read(dest):
    runs = [receipts(dest, j) for j in range(3)]
    ex = []
    f = dest / "extra"
    for i in range(3):
        file = f / f"private_round{i}.jsonl"
        assert sha(file) == json.loads((f / "lock.json").read_bytes())["rounds"][str(i)]
        v = {
            (a["path"], a["method"]): a["events"]
            for a in map(json.loads, file.read_bytes().splitlines())
        }
        assert len(v) == 1141 * len(EXTRA)
        ex.append(v)
    f = dest / "proof"
    file = f / "private.jsonl"
    assert sha(file) == json.loads((f / "lock.json").read_bytes())["rows"]
    g = (
        pd.DataFrame(map(json.loads, file.read_bytes().splitlines()))
        .set_index("path")
        .fillna(0)
        .astype("int64")
    )
    assert len(g) == 1141 and g.index.is_unique
    return runs, ex, g


def verify(root, dest):
    runs, ex, g = read(dest)
    old = root / "space19f"
    d, past = historical(root, old)
    truth = history(old / "extra")[0]
    assert set(g.index) == set(d.index)
    assert (g.k.sum(), g.W.sum(), g.p1.sum(), g.proven.sum()) == (
        3174,
        4394,
        3148,
        1141,
    )
    assert (
        (g.p1 <= g.p2)
        & (g.p2 <= g.p3)
        & (g.p3 <= g.k)
        & (g.k <= g.W)
        & (g.W == g.J)
        & (g.W <= g.wseed)
    ).all()
    assert (
        (g.bandlo < 1000000) & ((g.bandhi >= 1000000) | ((g.bandhi == -1) & (g.k == 0)))
    ).all()
    assert ((g.stopped == 0) & (g.calls <= 20000)).all()

    def sig(a):
        return {k: v for k, v in a.items() if k != "ns"}

    rows = []
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        a = g.loc[p]
        b = truth[p, "F3"]
        full = tuple(range(len(y)))
        assert (len(y), site, mix) == (r.n, r.site, r.mixed)
        assert (
            b["complete"]
            and a.k == r.k
            and a.W == b["W"]
            and a.p1 == b["p"]
            and a.m == b["m"]
        )
        assert min(map(width, b["sols"])) == a.W
        lo, hi = int(r.lo), int(r.hi)
        memo = {full: (lo, hi), (): (0, 0)}
        for t in LEVELS:
            tab = []
            for batch, src, methods in [("main", runs, METHODS), ("extra", ex, EXTRA)]:
                if batch == "extra" and t != 1000:
                    continue
                for m in methods:
                    rec = [q[p, m][str(t)] for q in src]
                    z = rec[0]
                    assert all(sig(s) == sig(z) for s in rec)
                    if not m.startswith("G"):
                        assert sig(z) == sig(past[0][p, m]["events"][str(t)])
                    if batch == "extra":
                        ref = runs[0][p, {"G8": "G6", "G9": "G7"}.get(m, m)]["1000"]
                        assert all(
                            z[k] == ref[k] for k in ["S", "L", "U", "why", "size"]
                        )
                    S = tuple(z["S"])
                    assert (
                        S == tuple(sorted(set(S)))
                        and set(S) <= set(full)
                        and len(S) == z["size"]
                    )
                    assert (
                        z["why"] != "unresolved"
                        and 0 <= z["U"] - z["L"] < t
                        and z["U"] >= lo
                        and z["L"] <= hi
                    )
                    if t == 1000:
                        assert len(S) >= a.k and width(S) >= a.W
                        if len(S) == a.k:
                            assert list(S) in b["sols"]
                    if S not in memo:
                        memo[S] = sub(y, h, S)
                    l, u = memo[S]
                    assert l <= hi and z["L"] <= u
                    memo[S] = max(l, z["L"]), u
                    tab.append((batch, m, S, z, [q["ns"] for q in rec]))
            for batch, m, S, z, times in tab:
                l, u = memo[S]
                gap = z["U"] - z["L"]
                left, right = (
                    (max(0, lo - u), min(gap, hi - l)) if S != full else (0, 0)
                )
                assert 0 <= left <= right < t
                rows.append(
                    dict(
                        path=p,
                        batch=batch,
                        method=m,
                        tol=t,
                        size=len(S),
                        span=width(S),
                        elapsed=sum(h[S[0] : S[-1]]) if S else 0,
                        low=left,
                        high=right,
                        cert=gap,
                        indices=str(S),
                        L=z["L"],
                        U=z["U"],
                        why=z["why"],
                        **{
                            k: z.get(k, 0)
                            for k in [
                                "queries",
                                "crops",
                                "improved",
                                "introduced",
                                "reject",
                                "retry",
                                "late",
                                "skip",
                            ]
                        },
                        **{f"ns{i}": v for i, v in enumerate(times)},
                    )
                )
    f = pd.DataFrame(rows)
    assert len(f) == 1141 * 29
    return d, g, f


def saveproof(d, g, out):
    data = []
    for tag, x in groups(d):
        a = g.loc[x.index]
        left = 1000000 - a.bandlo
        right = (a.bandhi - 1000000).where(a.k > 0, 10**15)
        gap = np.minimum(left, right)
        z = dict(
            group=tag,
            count=len(a),
            empty=(a.k == 0).sum(),
            k_sum=a.k.sum(),
            W_sum=a.W.sum(),
            seed_k=(a.seed == a.k).sum(),
            seed_both=((a.seed == a.k) & (a.wseed == a.W)).sum(),
            mandatory=(a.m == a.k).sum(),
            fast_nonempty=a.fast.sum(),
            verified=a.proven.sum(),
            calls=a.calls.sum(),
            calls_max=a.calls.max(),
            seconds=a.ns.sum() / 1e9,
            fine=a.fine.sum(),
            unresolved=a.stopped.sum(),
            pairs=a.pairs.sum(),
            core_sum=a.core.sum(),
            k_core_sum=np.maximum(a.k, a.core).sum(),
            core_W=(a.core == a.W).sum(),
            p1_core_W=(np.maximum(a.p1, a.core) == a.W).sum(),
            k_core_W=(np.maximum(a.k, a.core) == a.W).sum(),
            min_margin_um=gap.min() / 1000,
            median_margin_um=gap.median() / 1000,
            median_below_um=left.median() / 1000,
            median_above_nonempty_um=right[a.k > 0].median() / 1000,
        )
        for i in [1, 2, 3]:
            v = a["p" + str(i)]
            z.update(
                {
                    f"p{i}_sum": v.sum(),
                    f"p{i}_equal": (v == a.k).sum(),
                    f"p{i}_maxgap": (a.k - v).max(),
                    f"p{i}_cum_calls": a["c" + str(i)].sum() + a.calls[a.k == 0].sum(),
                    f"p{i}_cum_s": (a["ns" + str(i)].sum() + a.ns[a.k == 0].sum())
                    / 1e9,
                }
            )
        for delta in (1, 2, 10, 20, 100, 200, 500):
            z[f"pm{delta}um"] = ((left > delta * 1000) & (right >= delta * 1000)).sum()
        data.append(z)
    publish(data, out, "proof")
    publish(
        (
            dict(
                k=k,
                p1=p,
                p2=q,
                p3=r,
                count=len(x),
                joint=x.proven.sum(),
                W_sum=x.W.sum(),
                max_W=x.W.max(),
            )
            for (k, p, q, r), x in g.groupby(["k", "p1", "p2", "p3"])
        ),
        out,
        "layers",
    )


def aggregate(d, g, f, out):
    saveproof(d, g, out)
    data = []
    time = []
    pairs = []

    def times(x):
        return x[["ns0", "ns1", "ns2"]].to_numpy().T

    for (batch, t), v in f.groupby(["batch", "tol"]):
        by = {m: a.set_index("path") for m, a in v.groupby("method")}
        for tag, x in groups(d):
            ref = g.loc[x.index]
            sel = {m: a.loc[x.index] for m, a in by.items()}
            for m, q in sel.items():
                base = dict(batch=batch, group=tag, tol_um=t, method=m, count=len(q))
                s = q["size"]
                w = q.span
                opt = {}
                if t == 1000:
                    opt = dict(
                        at_k=(s == ref.k).sum(),
                        at_W=(w == ref.W).sum(),
                        both=((s == ref.k) & (w == ref.W)).sum(),
                    )
                data.append(
                    dict(
                        **base,
                        certified=(q.cert < t).sum(),
                        positions=x.n.sum(),
                        size_sum=s.sum(),
                        max_size=s.max(),
                        median_size=s.median(),
                        span_sum=w.sum(),
                        span_max=w.max(),
                        span_median=w.median(),
                        span_p95=w.quantile(0.95),
                        duration_s=q.elapsed.sum() / 1e6,
                        **opt,
                        mean_lo=q.low.mean(),
                        mean_hi=q.high.mean(),
                        median_lo=q.low.median(),
                        median_hi=q.high.median(),
                        max_lo=q.low.max(),
                        max_hi=q.high.max(),
                        cert_p95=q.cert.quantile(0.95),
                        cert_max=q.cert.max(),
                        **{
                            k: q[k].sum()
                            for k in [
                                "crops",
                                "queries",
                                "improved",
                                "introduced",
                                "reject",
                                "retry",
                                "late",
                                "skip",
                            ]
                        },
                        **{
                            "via_" + k: (q.why == k).sum()
                            for k in [
                                "empty",
                                "pair",
                                "triple",
                                "dual",
                                "crop",
                                "full",
                                "polish",
                            ]
                        },
                    )
                )
                for b in ["D0", "G4"] if batch == "main" else ["G4", "G6", "G7"]:
                    time.append(
                        dict(**base, control=b, **time_stats(times(q), times(sel[b])))
                    )
                for b in (
                    ["D0", "A2", "F2", "G6"] if batch == "main" else ["G6", "G7", "G8"]
                ):
                    if m == b:
                        continue
                    c = sel[b]
                    pairs.append(
                        dict(
                            **base,
                            control=b,
                            same=(q.indices == c.indices).sum(),
                            same_U=(q.U == c.U).sum(),
                            same_L=(q.L == c.L).sum(),
                            fewer=(s < c["size"]).sum(),
                            more=(s > c["size"]).sum(),
                            narrower=(w < c.span).sum(),
                            wider=(w > c.span).sum(),
                            shorter=(q.elapsed < c.elapsed).sum(),
                            longer=(q.elapsed > c.elapsed).sum(),
                            loss_down=(q.high < c.low).sum(),
                            loss_up=(q.low > c.high).sum(),
                        )
                    )
    publish(data, out, "method")
    publish(time, out, "timing")
    publish(pairs, out, "compare")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        root, dest, out = map(Path, sys.argv[1:])
        guard(dest)
        d, g, f = verify(root, dest)
        file = dest / "private_eval.csv"
        if not file.exists():
            f.to_csv(file, index=False, mode="x")
        aggregate(d, g, f, out)
