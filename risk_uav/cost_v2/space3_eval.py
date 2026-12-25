"""Score frozen development estimates, including misses and cross-frame propagation."""

from pathlib import Path
import json, sys
import pandas as pd
import numpy as np
from space3_motion import (
    HERE,
    PUBLIC,
    DEV,
    KEY,
    METHODS,
    read,
    hashed,
    guard,
    save,
    xy,
    norm,
)

IDENT = ["site", "seq", "obj"]
BANDS = {
    "all": (-np.inf, np.inf),
    "90+": (90, np.inf),
    "120+": (120, np.inf),
    "0-30": (-np.inf, 30),
    "30-60": (30, 60),
    "60-90": (60, 90),
    "90-120": (90, 120),
}
SCOPE = ["all", "90+", "120+"]


def pair(d, prior, methods):
    r = read(prior / "observations.csv")
    assert len(r) == 72525 and r.matched.sum() == 58946 and set(r.site) == set(DEV)
    assert len(d) == 70232 and set(d.site) == set(DEV) and not d.duplicated(KEY).any()
    assert not r.duplicated([*IDENT, "frame"]).any()
    q = r[KEY + ["obj", "kind", "X", "tx", "ty", "matched"]].merge(
        d, on=KEY, how="left", validate="many_to_one"
    )
    assert q.matched.equals(q.path.notna()) and not q[q.matched].duplicated(KEY).any()
    ref = q[["tx", "ty"]].to_numpy()
    for m in methods:
        q[m] = norm(xy(q, m) - ref)
        assert np.isfinite(q[m]).equals(q.matched)
        if m in ["H", "S", "F", "R"]:
            assert (r[m] - q[m]).abs().max() < 1e-5
    assert q.groupby(IDENT).ngroups == 1179
    return q


def sites(d):
    yield "all", d
    yield from d.groupby("site")


def bands(d, scope=BANDS):
    for b in scope:
        lo, hi = BANDS[b]
        yield b, d[(d.X >= lo) & (d.X < hi)]


def quick(v, m, base):
    y = v[m].to_numpy()
    b = v[base].to_numpy()
    med, p90, p99 = np.quantile(y, [0.5, 0.9, 0.99])
    return dict(
        method=m,
        n=len(v),
        mean=y.mean(),
        median=med,
        p90=p90,
        p99=p99,
        maximum=y.max(),
        rmse=np.sqrt(np.mean(y * y)),
        over=(y > 10).sum(),
        over20=(y > 20).sum(),
        hit=(y <= 2).sum(),
        new=((y > 10) & (b <= 10)).sum(),
        fixed=((y <= 10) & (b > 10)).sum(),
        better=(y < b - 1e-7).sum(),
        worse=(y > b + 1e-7).sum(),
    )


def evaluation(q, d, methods, base, detail):
    a = q[q.matched].copy()
    pos = []
    seq = []
    units = []
    diag = []
    for s, z in sites(q):
        for band, h in bands(z):
            g = h[h.matched]
            for m in methods:
                row = quick(g, m, base)
                pos.append(
                    dict(site=s, band=band, ref=len(h), **row, full=row["hit"] / len(h))
                )
    for (s, seqid), z in q.groupby(["site", "seq"]):
        for b, h in bands(z, SCOPE):
            g = h[h.matched]
            if g.empty:
                continue
            for m in detail:
                seq.append(
                    dict(site=s, seq=seqid, band=b, ref=len(h), **quick(g, m, base))
                )
    ordered = q.sort_values(["seq", "frame"])
    ends = ordered.groupby(IDENT).agg(
        x0=("tx", "first"), x1=("tx", "last"), y0=("ty", "first"), y1=("ty", "last")
    )
    length = np.hypot(ends.x1 - ends.x0, ends.y1 - ends.y0)
    long = length[length >= 35].index
    for s, z in sites(a):
        for b, g in [
            *bands(z, SCOPE),
            ("ge35", z[pd.MultiIndex.from_frame(z[IDENT]).isin(long)]),
        ]:
            for u, keys in [("track", IDENT), ("seq", ["site", "seq"])]:
                avg = g.groupby(keys)[detail].mean()
                risk = g.groupby(keys)[detail].max()
                for m in detail:
                    delta = avg[m] - avg[base]
                    units.append(
                        dict(
                            site=s,
                            band=b,
                            method=m,
                            unit=u,
                            n=len(g),
                            units=len(avg),
                            mean=avg[m].mean(),
                            better=(delta < -1e-7).sum(),
                            worse=(delta > 1e-7).sum(),
                            affected=(risk[m] > 10).sum(),
                            new=((risk[m] > 10) & (risk[base] <= 10)).sum(),
                            fixed=((risk[m] <= 10) & (risk[base] > 10)).sum(),
                        )
                    )
    a["size"] = a.path.map(d.groupby("path").size())
    a["mixed"] = a.groupby("path")["obj"].transform("nunique") > 1
    a["run"] = a.groupby("path")[base].transform(lambda x: (x > 10).sum())
    a["end"] = (a.frame == a.path.map(d.groupby("path").frame.min())) | (
        a.frame == a.path.map(d.groupby("path").frame.max())
    )
    for band, g in bands(a, SCOPE):
        masks = {
            "no_0058": g.seq != "0058",
            "single": g["size"] == 1,
            "2-5": g["size"].between(2, 5),
            "6-20": g["size"].between(6, 20),
            "21+": g["size"] >= 21,
            "none": g.local_mass == 0,
            "supported": g.local_mass > 0,
            "mixed": g.mixed,
            "one": ~g.mixed,
            "end": g.end,
            "inside": ~g.end,
            "bad0": g.run == 0,
            "bad1": g.run == 1,
            "bad2-4": g.run.between(2, 4),
            "bad5+": g.run >= 5,
        }
        for k in sorted(g.kind.unique()):
            masks[k] = g.kind == k
        for label, mask in masks.items():
            z = g[mask]
            if len(z) == 0:
                continue
            for m in detail:
                diag.append(
                    dict(
                        band=band,
                        group=label,
                        paths=z.path.nunique(),
                        **quick(z, m, base)
                    )
                )
    t = pd.DataFrame(pos)
    stat = ["mean", "p90", "p99", "rmse", "full"]
    total = ["n", "ref", "over", "new", "fixed", "over20", "hit"]
    g = t[t.site != "all"].groupby(["method", "band"])
    macro = (
        g[stat].mean().join(g[total].sum()).join(g[["maximum"]].max())
    ).reset_index()
    return {
        "position": t,
        "macro": macro,
        "sequences": pd.DataFrame(seq),
        "units": pd.DataFrame(units),
        "subgroups": pd.DataFrame(diag),
        "kinematics": kinematics(a, detail),
    }


def kinematics(a, detail):
    # Derivatives are scored on exactly paired endpoints. Reference IDs only enter
    # this diagnostic, not the solver. No interpolation at missed frames.
    arr = []
    a = a.sort_values(["path", "frame"]).reset_index(drop=True)
    index = pd.MultiIndex.from_frame(a[["path", "obj", "frame"]])

    def offset(f):
        return index.get_indexer(
            pd.MultiIndex.from_arrays([a.path, a.obj, a.frame + f])
        )

    i, j, k = offset(-5), np.arange(len(a)), offset(5)
    t = a.stamp.to_numpy()
    l, r = (t[j] - t[i]) / 1e6, (t[k] - t[j]) / 1e6
    left = (i >= 0) & (l >= 0.35) & (l <= 0.65)
    right = (k >= 0) & (r >= 0.35) & (r <= 0.65)
    ref = a[["tx", "ty"]].to_numpy()
    for mode in ["velocity", "accel"]:
        valid = left if mode == "velocity" else left & right
        h = a[valid]
        x, y, z = i[valid], j[valid], k[valid]
        tl, tr = l[valid, None], r[valid, None]

        def derivative(p):
            v = (p[y] - p[x]) / tl
            if mode == "velocity":
                return v
            return 2 * ((p[z] - p[y]) / tr - v) / (tl + tr)

        target = derivative(ref)
        for m in detail:
            pred = derivative(xy(a, m))
            diff = norm(pred - target)
            for b in SCOPE:
                keep = h.X.to_numpy() >= BANDS[b][0]
                vals = diff[keep]
                arr.append(
                    dict(
                        band=b,
                        method=m,
                        quantity=mode,
                        n=len(vals),
                        mean=vals.mean(),
                        median=np.median(vals),
                        p90=np.quantile(vals, 0.9),
                        pred_mean=norm(pred[keep]).mean(),
                        ref_mean=norm(target[keep]).mean(),
                    )
                )
    return pd.DataFrame(arr)


def decision(t, method, base):
    s = t["position"]
    g = s[s.site != "all"].set_index(["method", "band", "site"]).sort_index()
    a, b = (g.loc[(m, "all"), "mean"] for m in (method, base))
    m = t["macro"].set_index(["method", "band"])
    h = s[s.site == "all"].set_index(["method", "band"])
    flags = {}
    for name, df, band, col in [
        ("macro", m, "all", "mean"),
        ("tail", m, "all", "p90"),
        ("far_macro", m, "120+", "mean"),
        ("over", h, "all", "over"),
        ("far", h, "120+", "mean"),
        ("far_over", h, "120+", "over"),
    ]:
        flags[name] = bool(df.loc[(method, band), col] < df.loc[(base, band), col])
    flags["sites"] = bool((a <= b).all())
    flags["max"] = bool(
        h.loc[(method, "all"), "maximum"] <= h.loc[(base, "all"), "maximum"]
    )
    return dict(**flags, passed=all(flags.values()))


def publish(t, folder, extra):
    for k, v in t.items():
        save(folder / (k + ".csv"), v)
    rec = {**extra, "tables": {k: hashed(folder / (k + ".csv")) for k in t}}
    save(folder / "receipt.json", rec)
    print(
        t["macro"][t["macro"].band.isin(["all", "120+"])]
        .pivot(
            index="method", columns="band", values=["mean", "p90", "over", "maximum"]
        )
        .round(4)
    )
    print(extra.get("decision"))


def run(prior, out):
    guard(out)
    lock = PUBLIC / "solver.json"
    assert json.loads(lock.read_bytes())["positions"] == hashed(out / "positions.csv")
    d = read(out / "positions.csv")
    q = pair(d, prior, METHODS)
    save(out / "observations.csv", q)
    t = evaluation(q, d, METHODS, "R", ["H", "R", "MA", "A3", "Q", "T", "TA", "HT"])
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(lock),
            baseline="R",
            primary="T",
            references=hashed(prior / "observations.csv"),
            decision={b: decision(t, "T", b) for b in ["H", "R"]},
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
