"""Audit sealed results against prior bounds and complete sets. Never imported by proposal code."""

from space19h_eval import (
    json,
    sys,
    Path,
    sha,
    guard,
    load,
    paths,
    historical,
    history,
    read,
    groups,
    sub,
    np,
    pd,
    publish,
    Counter,
    width,
    time_stats,
    threadpool_limits,
)
from space19i_verify import check, T
from space19i_exact import raw, IntegerProof
from space19i_bench import sig, METHODS
from space19h_algo import STEPS


def prior(root):
    dest = root / "space19h"
    f = dest / "private_margin.jsonl"
    assert sha(f) == (dest / "margin.lock").read_text()
    a = {z["path"]: z for z in map(json.loads, f.read_bytes().splitlines())}
    old, _ = load(dest)
    d, _ = historical(root, root / "space19f")
    assert set(a) == set(old) == set(d.index)
    for p, r in d.iterrows():
        m = set(a[p]["must"]) | set(old[p]["must"])
        l = max(
            r.k,
            old[p]["lower"],
            4 if not r.exact and (old[p]["strict"] or r.E3hi < r.lo) else 0,
            len(m),
        )
        u = min(
            len(old[p]["S"]),
            3 if r.exact else r.n,
            2 if r.route == "pair" else r.n,
            len(a[p]["S"]),
        )
        assert l <= u
        yield p, l, u, r, m, set(a[p]["S"]) & set(old[p]["S"])


def exact_audit(root, dest, out):
    f = dest / "exact/private_exact.jsonl"
    assert sha(f) == (f.parent / "exact.lock").read_text()
    batch = {z["path"]: z for z in map(json.loads, f.read_bytes().splitlines())}
    d, _ = historical(root, root / "space19f")
    assert len(batch) == 1141
    rows = []
    for (p, l, u, r, m, small), (pp, site, mix, y, h) in zip(
        prior(root), paths(root), strict=True
    ):
        assert p == pp
        c = batch[p]["cert"]
        k = -1
        if c is not None:
            if not c["S"]:
                P = IntegerProof(y, h)
                assert raw(P.y, h, P.D)
                k = 0
            else:
                k = check(y, h, c)
                t = c["Z"][2 * width(c["S"])]
                R = c["radius"]
                assert (t - R) * 10**12 <= int(r.hi) ** 2 * T and (
                    t + R
                ) * 10**12 >= int(r.lo) ** 2 * T
            assert l <= k <= u and m <= set(c["S"]) <= small
        rows.append(
            dict(
                path=p,
                k0=k,
                old_l=l,
                old_u=u,
                open=l != u,
                k=int(r.k),
                span=width(c["S"]) if c else -1,
                **batch[p]["diag"],
            )
        )
    z = pd.DataFrame(rows).fillna(0).set_index("path")
    z.to_csv(dest / "private_exact_eval.csv")
    assert sum(z.open) == 29
    a = []
    b = []
    for name, x in [*groups(d), ("open29", d.loc[z.index[z.open]])]:
        f = z.loc[x.index]
        a.append(
            dict(
                group=name,
                n=len(f),
                prior_unknown=f.open.sum(),
                old_lower=f.old_l.sum(),
                old_upper=f.old_u.sum(),
                unknown=(f.k0 < 0).sum(),
                unique_positive=(f.k0 > 0).sum(),
                total=f.k0.sum(),
                approx=f.k.sum(),
                extra=(f.k0 > f.k).sum(),
                max_increase=(f.k0 - f.k).max(),
                total_span=f.span.sum(),
                max_span=f.span.max(),
                **{
                    key: int(f[key].sum())
                    for key in ["models", "square", "stationary", "no_link"]
                    if key in f
                },
            )
        )
        for (k0, k), n in sorted(Counter(zip(f.k0, f.k)).items()):
            b.append(dict(group=name, exact=k0, approx=k, count=n))
    publish(a, out, "exact")
    publish(b, out, "transition")
    return z


def timing(root, dest, out, e):
    folder = dest / "bench"
    lock = json.loads((folder / "lock.json").read_bytes())
    runs = []
    for i, v in enumerate(lock["files"]):
        f = folder / f"private_{i}.jsonl"
        assert sha(f) == v
        b = {
            (r["path"], r["m"]): r["z"]
            for r in map(json.loads, f.read_bytes().splitlines())
        }
        assert len(b) == 1141 * 5
        if i:
            assert all(sig(z) == sig(runs[0][k]) for k, z in b.items())
        runs.append(b)
    assert len(runs) == 3
    folder = root / "space19h/extra"
    f = folder / "private_0.jsonl"
    assert sha(f) == json.loads((folder / "lock.json").read_bytes())["0"]
    H = {
        z["path"]: z["z"]
        for z in map(json.loads, f.read_bytes().splitlines())
        if z["m"] == "H4"
    }
    truth = history(root / "space19f/extra")[0]
    d, _ = historical(root, root / "space19f")
    _, _, g = read(root / "space19g")
    acc = []
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]
        k, W = int(r.k), int(g.at[p, "W"])
        sol = truth[p, "F3"]
        assert sol["complete"] and W == sol["W"] == min(map(width, sol["sols"]))
        assert sig(H[p]) == sig(runs[0][p, "I0"])
        full = tuple(range(len(y)))
        lo, hi = int(r.lo) * 1000, int(r.hi) * 1000
        memo = {full: (lo, hi), (): (0, 0)}
        for m in METHODS:
            z = runs[0][p, m]
            S = tuple(z["S"])
            assert S == tuple(sorted(set(S))) and set(S) <= set(full)
            gap = z["U"] - z["L"]
            assert 0 <= gap < 10**6 and z["L"] <= hi and z["U"] >= lo
            j = width(S)
            if m != "G4" and z["complete"]:
                assert (len(S), z["W"], j) == (k, W, W) and list(S) in sol["sols"]
            if S not in memo:
                a, b = sub(y, h, S)
                memo[S] = 1000 * a, 1000 * b
            l, u = memo[S]
            assert l <= hi and u >= z["L"]
            a, b = (
                (max(0, lo - u), min(gap, hi - max(l, z["L"]))) if S != full else (0, 0)
            )
            assert 0 <= a <= b < 10**6
            acc.append(
                dict(
                    path=p,
                    method=m,
                    size=len(S),
                    span=j,
                    elapsed_us=sum(h[S[0] : S[-1]]) if S else 0,
                    low_nm=a,
                    high_nm=b,
                    cert_nm=gap,
                    both=len(S) == k and j == W,
                    same=list(S) == H[p]["S"],
                    **{
                        key: z.get(key, 0)
                        for key in [
                            "complete",
                            "W",
                            "calls",
                            "cones",
                            "fine",
                            "pairs",
                            "fallback",
                            "init_cones",
                            "shared",
                            "local",
                            "compact",
                            "free",
                            "direct",
                            "miss",
                            "skip",
                            "inherited",
                            "reuse",
                            "saved",
                        ]
                        + [s + "_queries" for s in STEPS]
                    },
                )
            )
    df = pd.DataFrame(acc)
    df.to_csv(dest / "private_accuracy.csv", index=False)
    quality = []
    times = []
    calls = []
    parts = []
    for name, x in groups(d):
        ids = x.index

        def ts(m, key="ns"):
            return np.array([[r[p, m].get(key, 0) for p in ids] for r in runs])

        for m in METHODS:
            f = df[(df.method == m) & df.path.isin(ids)]
            assert len(f) == len(x)
            header = dict(group=name, method=m, n=len(f))
            quality.append(
                dict(
                    **header,
                    **f[["complete", "size", "W", "span", "elapsed_us", "both", "same"]]
                    .sum()
                    .to_dict(),
                    **{
                        col + suffix: fn(f[col])
                        for col in ["low_nm", "high_nm", "cert_nm"]
                        for suffix, fn in [("_mean", np.mean), ("_max", np.max)]
                    },
                )
            )
            times.append(
                dict(**header, **time_stats(ts(m), ts("I0") if m != "G4" else None))
            )
            if m != "G4":
                calls.append(
                    dict(**header, **f.loc[:, "calls":"saved"].sum().to_dict())
                )
                for s in STEPS:
                    parts.append(
                        dict(
                            **header,
                            step=s,
                            queries=f[s + "_queries"].sum(),
                            median_s=np.median(ts(m, s + "_ns").sum(axis=1)) / 1e9,
                        )
                    )
    for table, key in [
        (quality, "quality"),
        (times, "timing"),
        (calls, "calls"),
        (parts, "stages"),
    ]:
        publish(table, out, key)


if __name__ == "__main__":
    assert __debug__
    if not __debug__:
        raise ValueError("Enable assertions")
    root, dest, out = map(Path, sys.argv[1:])
    guard(dest)
    with threadpool_limits(limits=1):
        e = exact_audit(root, dest, out)
        timing(root, dest, out, e)
