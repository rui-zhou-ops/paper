"""19F. Verify locked benchmarks against the original denominators, then publish aggregates."""

from space19e_eval import (
    pd,
    np,
    cases,
    groups,
    time_stats,
    sub,
    readruns,
    threadpool_limits,
)
from space19f_local import (
    receipts,
    guard,
    sha,
    paths,
    json,
    Path,
    sys,
    METHODS,
    width,
    Counter,
)
from space19f_algo import LEVELS, key


def verify(root, dest):
    runs = [receipts(dest, j) for j in range(3)]
    hist = readruns(root / "space19e")[0]
    folder = root / "space19d"
    for a, b in (
        ("cases", "20ccbce00f6de5d4adda4fd974c822eb064661932c1751755cf80d8f45c642cb"),
        (
            "mechanisms",
            "2f90250b9c464f398eeb636dda700e2a459d583485c8f2f03a2650b0a03078c8",
        ),
    ):
        assert sha(folder / f"private_{a}.csv") == b
    d = cases(root, folder)
    assert (len(d), d.n.sum(), d.hard.sum(), d.long.sum(), d.k.sum()) == (
        1141,
        58946,
        113,
        963,
        3174,
    )

    def sig(z):
        return {
            t: {k: v for k, v in e.items() if k != "ns"} for t, e in z["events"].items()
        }

    for p in d.index:
        for m in METHODS:
            s = sig(runs[0][p, m])
            assert all(sig(b[p, m]) == s for b in runs[1:])
            if m in ("A1", "A2", "D0"):
                assert s == sig(hist[p, m])
    return d, runs


def losses(root, dest, d, runs):
    rows = []
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        assert (len(y), site, mix) == (r.n, r.site, r.mixed)
        lo, hi = int(r.lo), int(r.hi)
        full = tuple(range(len(y)))
        memo = {full: (lo, hi), (): (0, 0)}
        for t in LEVELS:
            Lmax = {}
            for m in METHODS:
                z = runs[0][p, m]["events"][str(t)]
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
                    assert len(S) >= r.k and (not r.hard or width(S) >= r.window)
                if m in ("F1", "F2"):
                    ref = runs[0][p, {"F1": "A2", "F2": "F1"}[m]]["events"][str(t)]
                    assert key(S)[:2] <= key(ref["S"])[:2] and z["U"] == ref["U"]
                    if m == "F1":
                        assert set(S) <= set(ref["S"])
                if S not in memo:
                    memo[S] = sub(y, h, S)
                a, b = memo[S]
                assert a <= hi and b >= z["L"]
                memo[S] = (max(a, z["L"]), b)
                Lmax[m] = (S, z)
            for m, (S, z) in Lmax.items():
                l, u = memo[S]
                gap = z["U"] - z["L"]
                a, b = (max(0, lo - u), min(gap, hi - l)) if S != full else (0, 0)
                assert 0 <= a <= b < t
                rows.append(
                    dict(
                        path=p,
                        method=m,
                        tol=t,
                        size=len(S),
                        span=width(S),
                        elapsed=sum(h[S[0] : S[-1]]) if S else 0,
                        low=a,
                        high=b,
                        cert=gap,
                        **{
                            k: z.get(k, 0)
                            for k in [
                                "deletions",
                                "swaps",
                                "lowered",
                                "tighter",
                                "queries",
                                "protected",
                                "removals",
                                "failures",
                                "conic",
                                "attempts",
                                "filtered",
                            ]
                        },
                        **{
                            f"ns{i}": run[p, m]["events"][str(t)]["ns"]
                            for i, run in enumerate(runs)
                        },
                    )
                )
    f = pd.DataFrame(rows)
    f.to_csv(dest / "private_eval.csv", index=False, mode="x")
    return f


def publish(rows, out, name):
    a = pd.DataFrame(rows)
    assert not set(a) & {"path", "S", "obj", "tid", "frame", "stamp", "seq"}
    out.mkdir(exist_ok=True, parents=True)
    a.to_csv(
        out / (name + ".csv"), index=False, lineterminator="\n", float_format="%.12g"
    )
    print(name, len(a))


def aggregate(d, f, out):
    by = {(t, m): v.set_index("path") for (t, m), v in f.groupby(["tol", "method"])}
    data = []
    time = []
    pair = []

    def times(a):
        return a[["ns0", "ns1", "ns2"]].to_numpy().T

    for g, x in groups(d):
        for t in sorted(LEVELS):

            def pick(m):
                return by[t, m].loc[x.index]

            for m in METHODS:
                q = pick(m)
                base = dict(group=g, tol_um=t, method=m, count=len(q))
                time.append(dict(**base, **time_stats(times(q), times(pick("D0")))))
                size = q["size"]
                w = q.span
                hard = (x.hard == 1) & (t == 1000)
                data.append(
                    dict(
                        **base,
                        certified=(q.cert < t).sum(),
                        positions=x.n.sum(),
                        size_sum=size.sum(),
                        max_size=size.max(),
                        median_size=size.median(),
                        span_sum=w.sum(),
                        span_max=w.max(),
                        span_median=w.median(),
                        span_p95=w.quantile(0.95),
                        duration_s=q.elapsed.sum() / 1e6,
                        duration_max_s=q.elapsed.max() / 1e6,
                        shorter=(w < x.n).sum(),
                        minimal=(size == x.k).sum() if t == 1000 else "",
                        known_W=hard.sum(),
                        at_W=(hard & (w == x.window)).sum(),
                        both=(hard & (size == x.k) & (w == x.window)).sum(),
                        med_L=q.low.median(),
                        med_U=q.high.median(),
                        max_L=q.low.max(),
                        max_U=q.high.max(),
                        mean_L=q.low.mean(),
                        mean_U=q.high.mean(),
                        cert_max=q.cert.max(),
                        cert_p95=q.cert.quantile(0.95),
                        **{
                            k: q[k].sum()
                            for k in [
                                "deletions",
                                "swaps",
                                "lowered",
                                "tighter",
                                "queries",
                                "removals",
                                "protected",
                                "conic",
                                "attempts",
                                "filtered",
                                "failures",
                            ]
                        },
                    )
                )
                if m == "D0":
                    continue
                for ref in {
                    "A1": ["D0"],
                    "A2": ["A1"],
                    "F1": ["A2"],
                    "F2": ["F1", "A2"],
                }[m]:
                    a = pick(ref)
                    pair.append(
                        dict(
                            **base,
                            parent=ref,
                            smaller=(size < a["size"]).sum(),
                            larger=(size > a["size"]).sum(),
                            narrower=(w < a.span).sum(),
                            wider=(w > a.span).sum(),
                            shorter_time_span=(q.elapsed < a.elapsed).sum(),
                            longer_time_span=(q.elapsed > a.elapsed).sum(),
                            less_loss=(q.high < a.low).sum(),
                            more_loss=(q.low > a.high).sum(),
                            faster=(
                                np.median(times(q), axis=0)
                                < np.median(times(a), axis=0)
                            ).sum(),
                            max_increase=(w - a.span).max(),
                            max_decrease=(a.span - w).max(),
                        )
                    )
    for name, z in [("method", data), ("timing", time), ("compare", pair)]:
        publish(z, out, name)


def local(d, dest, out, runs):
    folder = dest / "local"
    file = folder / "private_local.jsonl"
    assert sha(file) == json.loads((folder / "lock.json").read_bytes())["rows"]
    A = {v["p"]: v for v in map(json.loads, file.read_bytes().splitlines())}
    assert len(A) == len(d)
    reports = []
    tests = []
    for g, x in groups(d):
        c = Counter()
        for p in x.index:
            c.update(A[p].get("checks", {}))
        tests.append(
            dict(
                group=g,
                count=len(x),
                **{
                    k: c[k]
                    for k in (
                        "calls",
                        "solves",
                        "coupled",
                        "open",
                        "uniform",
                        "actual",
                        "miss",
                        "no_side",
                    )
                },
            )
        )
        for tag in ("uniform", "actual", "joint", "union"):
            q = pd.DataFrame([A[p][tag] for p in x.index], index=x.index)
            hard = x.hard == 1
            sizes = pd.Series(
                [runs[0][p, "F2"]["events"]["1000"]["size"] for p in x.index],
                index=x.index,
            )
            assert (q.klow <= x.k).all() and (q.cert_k == (q.klow == sizes)).all()
            assert ((sizes == x.k) | (q.Jhi == x.n)).all() and (
                (x.k > 0) | (q.all_hi == 0)
            ).all()
            assert (
                (q.Wlo <= x.window)
                & (q.Whi >= x.window)
                & (q.Jhi >= x.window)
                & (q.all_hi >= x.window)
                | ~hard
            ).all()
            assert (
                (q.Wlo <= q.Whi).all()
                and (q.Whi <= q.Jhi).all()
                and (q.Jhi <= q.all_hi).all()
                and (q.all_hi <= x.n).all()
            )
            reports.append(
                dict(
                    group=g,
                    method=tag,
                    count=len(x),
                    positions=x.n.sum(),
                    positive=(x.k > 0).sum(),
                    **{
                        k: q[k].sum()
                        for k in (
                            "hits",
                            "klow",
                            "cert_k",
                            "Wlo",
                            "Whi",
                            "Jhi",
                            "all_hi",
                            "Wtight",
                            "Jtight",
                            "fixed_span",
                            "shrink",
                            "pos_bound",
                        )
                    },
                    W_width=(q.Whi - q.Wlo).sum(),
                    J_width=(q.Jhi - q.Wlo).sum(),
                    all_width=(q.all_hi - q.Wlo).sum(),
                    all_med=(q.all_hi - q.Wlo).median(),
                    cost_s=q.ns.sum() / 1e9,
                )
            )
    publish(reports, out, "local")
    publish(tests, out, "blocks")


def main(root, dest, out):
    guard(dest)
    d, runs = verify(root, dest)
    print("history verified", flush=True)
    file = dest / "private_eval.csv"
    f = pd.read_csv(file) if file.exists() else losses(root, dest, d, runs)
    assert len(f) == 1141 * 15 and not f.duplicated(["path", "method", "tol"]).any()
    aggregate(d, f, out)
    local(d, dest, out, runs)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
