"""Post-lock audit of exploratory 19F global certificates."""

from space19f_eval import (
    verify,
    publish,
    groups,
    sha,
    json,
    pd,
    np,
    paths,
    sys,
    Path,
    threadpool_limits,
    time_stats,
    sub,
    width,
    guard,
)


def extra(folder):
    lock = json.loads((folder / "lock.json").read_bytes())
    runs = []
    for i in range(3):
        file = folder / f"private_round{i}.jsonl"
        assert sha(file) == lock["rounds"][str(i)]
        tab = {}
        for row in map(json.loads, file.read_bytes().splitlines()):
            k = row["path"], row["method"]
            assert k not in tab
            tab[k] = row
        assert len(tab) == 1141 * 3
        runs.append(tab)
    return runs


def audit(root, dest, out):
    guard(dest)
    d, main = verify(root, dest)
    runs = extra(dest / "extra")
    file = dest / "local/private_local.jsonl"
    assert sha(file) == json.loads((dest / "local/lock.json").read_bytes())["rows"]
    local = {r["p"]: r for r in map(json.loads, file.read_bytes().splitlines())}
    geom = pd.read_csv(dest / "private_geometry.csv").set_index("p")
    rows = []
    for p, _, _, y, h in paths(root):
        a = d.loc[p]

        def sig(z):
            return {
                k: v
                for k, v in z.items()
                if k not in ("ns", "setup_ns", "path", "method")
            }

        for m in ("D0", "A2", "F3"):
            assert all(sig(run[p, m]) == sig(runs[0][p, m]) for run in runs)
            if m != "F3":
                assert sig(runs[0][p, m]) == sig(main[0][p, m]["events"]["1000"])
        z = runs[0][p, "F3"]
        s = tuple(z["S"])
        assert (
            0 <= z["U"] - z["L"] < 10**6
            and len(s) >= a.k
            and z["U"] >= 1000 * a.lo
            and z["L"] <= 1000 * a.hi
        )
        l, u = sub(y, h, s)
        lo = max(0, 1000 * (a.lo - u))
        hi = min(z["U"] - z["L"], 1000 * a.hi - max(z["L"], 1000 * l))
        if len(s) == len(y):
            lo = hi = 0
        assert 0 <= lo <= hi < 10**6
        r = dict(
            p=p,
            completed=z["complete"],
            calls=z["calls"],
            fine=z["fine"],
            size=len(s),
            span=width(s),
            seconds=sum(h[s[0] : s[-1]]) / 1e6 if s else 0,
            cert=z["U"] - z["L"],
            minhit=int(len(s) == a.k),
            low=lo,
            high=hi,
        )
        if z["complete"]:
            sols = [tuple(t) for t in z["sols"]]
            J = min(map(width, sols))
            W = z["W"]
            top = max(map(width, sols))
            assert (
                len(s) == a.k
                and s in sols
                and width(s) == J
                and a.k <= W <= J <= top <= geom.loc[p, "graph"]
            )
            assert 0 <= z["m"] <= z["p"] <= a.k
            assert all(len(v) == a.k for v in sols)
            assert not a.hard or W == J == a.window
            for tag in ["uniform", "actual", "joint", "union"]:
                q = local[p][tag]
                assert (
                    q["Wlo"] <= W <= q["Whi"]
                    and J <= q["Jhi"]
                    and top <= q["all_hi"]
                    and q["hits"] <= z["p"]
                )
            r.update(
                mandatory=z["m"],
                pack=z["p"],
                saturated=int(z["p"] == a.k),
                singleton=int(z["m"] == a.k),
                W=W,
                J=J,
                Jmax=top,
                unique=int(len(sols) == 1),
                same_span=int(J == top),
                same_objectives=int(J == W),
                solutions=len(sols),
                nontrivial=int(top < len(y) and a.k > 0),
                all_margin=local[p]["joint"]["all_hi"] - top,
            )
            for m in ("A1", "A2", "F1", "F2"):
                cur = tuple(main[0][p, m]["events"]["1000"]["S"])
                assert width(cur) >= W
                if len(cur) == a.k:
                    assert cur in sols
                r[m + "W"] = int(width(cur) == W)
                r[m + "J"] = int(len(cur) == a.k and width(cur) == J)
                r[m + "both"] = int(len(cur) == a.k and width(cur) == W)
        rows.append(r)
    z = pd.DataFrame(rows).set_index("p")
    costs = []
    data = []
    for g, x in groups(d):
        q = z.loc[x.index]
        ok = q[q.completed == 1]

        def times(m, col="ns"):
            return np.array([[run[p, m][col] for p in x.index] for run in runs])

        for m in ("D0", "A2", "F3"):
            costs.append(
                dict(
                    group=g,
                    method=m,
                    count=len(x),
                    **time_stats(times(m), times("D0")),
                    setup_s=(
                        np.median(times(m, "setup_ns").sum(axis=1)) / 1e9
                        if m == "F3"
                        else ""
                    ),
                )
            )
        data.append(
            dict(
                group=g,
                count=len(x),
                complete=len(ok),
                size_sum=q["size"].sum(),
                span_sum=q.span.sum(),
                duration_s=q.seconds.sum(),
                minimal=q.minhit.sum(),
                calls=q.calls.sum(),
                max_calls=q.calls.max(),
                fine=q.fine.sum(),
                loss_means_lo_um=q.low.mean() / 1000,
                loss_means_hi_um=q.high.mean() / 1000,
                loss_max_lo_um=q.low.max() / 1000,
                loss_max_hi_um=q.high.max() / 1000,
                cert_max_um=q.cert.max() / 1000,
                **{
                    k: int(ok[k].sum())
                    for k in [
                        "mandatory",
                        "pack",
                        "saturated",
                        "singleton",
                        "W",
                        "J",
                        "Jmax",
                        "unique",
                        "same_span",
                        "same_objectives",
                        "solutions",
                        "nontrivial",
                        "all_margin",
                    ]
                    + [
                        m + t
                        for m in ("A1", "A2", "F1", "F2")
                        for t in ("W", "J", "both")
                    ]
                },
                max_solutions=ok.solutions.max(),
                max_Jdiff=(ok.Jmax - ok.J).max(),
                max_pdiff=(x.k.loc[ok.index] - ok.pack).max(),
            )
        )
    publish(data, out, "global")
    publish(costs, out, "global_time")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        audit(*map(Path, sys.argv[1:]))
