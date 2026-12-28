"""After lock only. No old receipt or path feature enters a selector."""

from space19e_algo import METHODS, LEVELS, IntegerProof, attempt, np
from space19d_tables import cases, groups, time_stats
from space19d_eval import (
    loadrounds,
    paths,
    guard,
    old,
    sha,
    json,
    Path,
    sys,
    threadpool_limits,
    pd,
)


def readruns(dest):
    folder = dest / "timed"
    lock = json.loads((folder / "lock.json").read_bytes())
    result = []
    for i in range(3):
        p = folder / f"private_round{i}.jsonl"
        assert sha(p) == lock["rounds"][str(i)]
        tab = {}
        for line in p.read_bytes().splitlines():
            r = json.loads(line)
            key = r["path"], r["method"]
            assert key not in tab
            tab[key] = r
        assert len(tab) == 1141 * len(METHODS)
        result.append(tab)
    return result


def baseline(root, dest, runs):
    base = root / "space19d"
    d = cases(root, base)
    assert (
        len(d),
        d.n.sum(),
        d.hard.sum(),
        d.exact.sum(),
        d.long.sum(),
        d.k.sum(),
    ) == (1141, 58946, 113, 958, 963, 3174)
    for group, cols in [("timed", ("D0", "D2", "D4")), ("extra", ("D7",))]:
        _, past = loadrounds(base, group)
        for p in d.index:
            for m in cols:

                def sig(z):
                    return [
                        {k: v for k, v in e.items() if k != "ns"}
                        for e in z["events"].values()
                    ]

                assert sig(runs[0][p, m]) == sig(past[0][p, m])
    return d


def sub(y, h, S):
    if len(S) < 2:
        return 0, 0
    i, j = min(S), max(S) + 1
    h = h[i : j - 1]
    y = y[i:j]
    z = attempt(
        IntegerProof(y, h),
        y,
        tuple(v - i for v in S),
        dict(attempt=0, bad=0, full=0, sub=0),
    )
    return (z[0], z[1]) if z else (0, 10**15)


def evaluate(root, dest, runs, d):
    # Tighten actual objective loss separately from the runtime certificate.
    # Cache by set and intersect with prior verified bounds.
    tab = runs[0]
    rows = []
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        n = len(y)
        lo, hi = int(r.lo), int(r.hi)
        assert n == r.n and site == r.site and mix == r.mixed
        full = tuple(range(n))
        memo = {full: (0, 0), (): (lo, hi)}
        if r.exact:
            memo[tuple(tab[p, "D4"]["cap"])] = (0, 0)
        cap = tuple(tab[p, "D2"]["cap"])
        if cap not in memo:
            memo[cap] = (int(r.D2gaplo), int(r.D2gaphi))
        for m in METHODS:
            report = tab[p, m]
            for t in LEVELS:
                s = str(t)
                z = report["events"][s]
                S = tuple(z["S"])
                assert (
                    z["why"] != "unresolved"
                    and z["size"] == len(S) == len(set(S)) <= z["used"] <= n
                )
                assert sorted(S) == list(S) and set(S).issubset(full)
                width = z["U"] - z["L"]
                assert 0 <= width < t and z["U"] >= lo and z["L"] <= hi
                if t == 1000:
                    assert len(S) >= r.k
                if m in ("A1", "A2"):
                    ctrl = tab[p, "D7"]["events"][s]
                    assert z["U"] == ctrl["U"] and set(S).issubset(ctrl["S"])
                if m in ("B1", "B2"):
                    assert S in (cap, full)
                if S not in memo:
                    l, u = sub(y, h, S)
                    assert l <= hi and z["L"] <= u
                    memo[S] = (max(0, lo - u), hi - l)
                a, b = memo[S]
                b = min(b, width, hi - z["L"])
                assert 0 <= a <= b < t
                rows.append(
                    dict(
                        path=p,
                        method=m,
                        tol=t,
                        lossL=a,
                        lossU=b,
                        width=width,
                        **{k: v for k, v in z.items() if k not in ("S", "ns")},
                        **{
                            f"ns{i}": run[p, m]["events"][s]["ns"]
                            for i, run in enumerate(runs)
                        },
                    )
                )
        if len(rows) % (300 * 24) == 0:
            print("objective checks", len(rows) // 24, flush=True)
    z = pd.DataFrame(rows).fillna(0)
    z.to_csv(dest / "private_eval.csv", index=False, mode="x")
    return z


def aggregate(d, z, runs, out):
    data = []
    cost = []
    diag = []
    why = (
        "first",
        "secondary",
        "bridge",
        "fallback",
        "empty",
        "moment",
        "formula",
        "anchor",
        "crop",
    )
    extra = (
        "full",
        "sub",
        "ext",
        "second",
        "reject",
        "bad",
        "cropped",
        "span",
        "mom",
        "attempt",
    )
    by = {(t, m): q.set_index("path") for (t, m), q in z.groupby(["tol", "method"])}
    tab = runs[0]
    for g, x in groups(d):
        for t in sorted(LEVELS):

            def pick(m):
                return by[t, m].loc[x.index]

            def times(q):
                return q[["ns0", "ns1", "ns2"]].to_numpy().T

            control = times(pick("D0"))
            for m in METHODS:
                q = pick(m)
                size = q["size"]
                key = dict(group=g, tol_um=t, method=m, count=len(x))
                cost.append(dict(**key, **time_stats(times(q), control)))
                ref = (
                    times(pick("D7" if m.startswith("A") else "D2"))
                    if m.startswith(("A", "B"))
                    else control
                )
                v = dict(
                    **key,
                    certified=(q.width < t).sum(),
                    positions=x.n.sum(),
                    size_sum=size.sum(),
                    mean=size.mean(),
                    median=size.median(),
                    max_size=size.max(),
                    shorter=(size < x.n).sum(),
                    le4=(size <= 4).sum(),
                    minimal=(size == x.k).sum() if t == 1000 else "",
                    gap_med_L=q.lossL.median(),
                    gap_med_U=q.lossU.median(),
                    gap_max_L=q.lossL.max(),
                    gap_max_U=q.lossU.max(),
                    width_max=q.width.max(),
                    width_p95=q.width.quantile(0.95),
                    path_wins_vs_parent=(
                        np.median(times(q), axis=0) < np.median(ref, axis=0)
                    ).sum(),
                    **{a: (q.why == a).sum() for a in why},
                    **{a: q[a].sum() for a in extra},
                )
                data.append(v)
            q1, q2, b1, b2, v0 = [pick(m) for m in ("A1", "A2", "B1", "B2", "D7")]
            gain = x["D2gaphi"] < t
            for q in [b1, b2]:
                assert ((q.why != "fallback") == gain).all()
            assert (q1["size"] <= v0["size"]).all() and (q2["size"] <= v0["size"]).all()
            diag.append(
                dict(
                    group=g,
                    tol_um=t,
                    count=len(x),
                    ideal4=(x.D6gaphi < t).sum(),
                    d2_true=gain.sum(),
                    d2_initial=(b1.why == "first").sum(),
                    second_valid=(b1.second - b1.reject).sum(),
                    new_proofs=(b1.why == "secondary").sum(),
                    bridge=(b1.why == "bridge").sum(),
                    bridge_without=(b2.why == "bridge").sum(),
                    true_fail=(~gain).sum(),
                    rejected_good=((b1.reject > 0) & gain).sum(),
                    A1_fewer=(q1["size"] < v0["size"]).sum(),
                    A2_fewer=(q2["size"] < v0["size"]).sum(),
                    A1_better=(q1["size"] < q2["size"]).sum(),
                    A2_better=(q2["size"] < q1["size"]).sum(),
                )
            )
    trials = []
    for g, x in groups(d):
        seq = [s for p in x.index for s in tab[p, "A1"]["trials"]]
        av = [s for p in x.index for s in tab[p, "B1"]["trials"]]
        if not seq:
            continue
        trials.append(
            dict(
                group=g,
                count=len(x),
                prefixes=len(seq),
                moment_tighter=sum(b > a for k, a, b, c, u in seq),
                formula_further=sum(c > b for k, a, b, c, u in seq),
                moment_pass=sum(u - b < 1000 for k, a, b, c, u in seq),
                formula_pass=sum(u - b >= 1000 > u - c for k, a, b, c, u in seq),
                secondary_runs=len(av),
                second_improve=sum(d is not None and d < c for a, b, c, d in av),
                rejected=sum(d is None for a, b, c, d in av),
            )
        )
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("method", data),
        ("timing", cost),
        ("compare", diag),
        ("trials", trials),
    ):
        frame = pd.DataFrame(rows)
        assert not set(frame) & {"path", "S", "stamp", "obj", "frame", "tid", "seq"}
        frame.to_csv(
            out / (name + ".csv"),
            index=False,
            lineterminator="\n",
            float_format="%.12g",
        )
    print("aggregate cells", len(data))


def main(root, dest, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(dest)
    runs = readruns(dest)
    d = baseline(root, dest, runs)
    print("prior stable", flush=True)
    f = dest / "private_eval.csv"
    z = pd.read_csv(f) if f.exists() else evaluate(root, dest, runs, d)
    assert len(z) == 1141 * 24 and not z.duplicated(["path", "method", "tol"]).any()
    aggregate(d, z, runs, out)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
