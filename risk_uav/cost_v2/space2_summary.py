"""Development aggregates, retaining every original pairing. Never select a new threshold here."""

from space2_map import DEV, WORK, OUT, sha, PLAN, SOURCE, write, dump, pd, np, json
from space2_cloud import OLD
from space1_summary import cuts
from space1_model import FEATURES
from space2_project import VARIANTS

METHODS = [
    "B",
    "A_fix",
    "P_fix",
    "S_fix",
    "H",
    "A_move",
    "P_move",
    "S_move",
    "A",
    "P",
    "S",
]
FAR = ["all", "90+", "120+"]


def position(g, ref, method):
    y = g[method]
    b = g.H
    return dict(
        method=method,
        n=len(y),
        ref=ref,
        mean=y.mean(),
        median=y.median(),
        p90=y.quantile(0.9),
        rmse=np.sqrt(np.mean(y * y)),
        maximum=y.max(),
        hit=(y <= 2).sum(),
        full=(y <= 2).sum() / ref,
        over=(y > 10).sum(),
        new=((b <= 10) & (y > 10)).sum(),
        fixed=((b > 10) & (y <= 10)).sum(),
        improved=(y < b).sum(),
    )


def uncertainty(g, role, k):
    y = g[role]
    r = g[f"{role}_Q{k}"]
    d = y - r
    assert (r > 0).all()
    return dict(
        method=role,
        radius="Q" + str(k),
        n=len(g),
        mean=r.mean(),
        p90=r.quantile(0.9),
        covered=(d <= 0).sum(),
        coverage=(d <= 0).mean(),
        shortfall=d.clip(lower=0).mean(),
        pinball=np.maximum(0.9 * d, -0.1 * d).mean(),
        over=(y > 10).sum(),
        outside10=((y > 10) & (d > 0)).sum(),
    )


def keys(g):
    for band in ["all", "90+"]:
        yield "all", band, g if band == "all" else g[g.X >= 90]
        for site, a in g.groupby("site"):
            yield site, band, a if band == "all" else a[a.X >= 90]
    for name, v in g.groupby("range5", observed=True):
        yield "all", str(name), v
        for site, b in v.groupby("site"):
            yield site, str(name), b


def main():
    a = cuts(pd.read_pickle(WORK / "cv.pkl"))
    r = cuts(pd.read_pickle(OLD / "refs.pkl"))
    assert (
        len(a) == r.matched.sum() == 58946
        and len(r) == 72525
        and set(a.site) == set(r.site) == set(DEV)
    )
    counts = {(s, b): len(g) for s, b, g in keys(r)}
    pos = []
    unc = []
    support = []
    for site, band, g in keys(a):
        info = dict(site=site, band=band)
        for m in METHODS:
            pos.append({**info, **position(g, counts[site, band], m)})
        for role in ["H", "S"]:
            for k in range(4):
                unc.append({**info, **uncertainty(g, role, k)})
        for level, mask in [
            ("direct", g.direct),
            ("nearby", (g.local_mass > 0) & ~g.direct),
            ("none", g.local_mass == 0),
        ]:
            v = g[mask]
            support.append(
                dict(
                    **info,
                    source=level,
                    n=len(v),
                    dz_abs=v.dz_surface.abs().mean(),
                    P_fix=v.P_fix.mean(),
                    S_fix=v.S_fix.mean(),
                    P_move=v.P_move.mean(),
                    S_move=v.S_move.mean(),
                    H=v.H.mean(),
                    P=v.P.mean(),
                    S=v.S.mean(),
                    H_over=(v.H > 10).sum(),
                    S_over=(v.S > 10).sum(),
                )
            )
    pos = write(pos, "position")
    unc = write(unc, "uncertainty")
    write(support, "support")
    macro = []
    for (m, b), g in pos[pos.site != "all"].groupby(["method", "band"]):
        assert len(g) == 4
        macro.append(
            dict(
                method=m,
                band=b,
                **g[["mean", "median", "p90", "rmse", "full"]].mean().to_dict(),
                over=g.over.sum(),
                new=g.new.sum(),
                fixed=g.fixed.sum(),
                hit=g.hit.sum(),
                n=g.n.sum(),
            )
        )
    macro = write(macro, "macro")
    seq = []
    for (s, number), g in a.groupby(["site", "seq"]):
        for role in ["H", "A", "P", "S"]:
            seq.append(
                dict(
                    site=s,
                    seq=number,
                    part=g.part.iloc[0],
                    **position(g, len(r[r.seq == number]), role),
                )
            )
    write(seq, "sequences")
    rank = []
    for role in ["H", "S"]:
        for j in range(4):
            q = pd.qcut(a[f"{role}_Q{j}"], 5, labels=False)
            for k, v in a.groupby(q):
                rank.append(dict(quintile=k + 1, **uncertainty(v, role, j)))
    write(rank, "rank")
    receipt = json.loads((WORK / "fit.json").read_bytes())
    assert sha(PLAN) == receipt["plan"]
    receipt.update(
        prior=sha(SOURCE),
        scans=sha(WORK / "scans.json"),
        maps=sha(WORK / "maps.json"),
        pairs=len(a),
        references=len(r),
        inputs=FEATURES,
        tables={
            name + ".csv": sha(OUT / (name + ".csv"))
            for name in (
                "split",
                "map",
                "terrain",
                "position",
                "macro",
                "support",
                "sequences",
                "uncertainty",
                "rank",
            )
        },
    )
    dump(OUT / "receipt.json", receipt)
    print(
        macro[macro.band.isin(FAR)]
        .pivot(index="method", columns="band", values=["mean", "p90", "over"])
        .round(4)
    )
    print(unc[(unc.site == "all") & unc.band.isin(FAR)].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
