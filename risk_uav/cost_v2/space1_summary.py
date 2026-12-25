"""Publish only aggregates. Full-reference rates count unpaired and invalid observations as misses."""

from space1_front import DEV, OUT, WORK, HERE, sha, json, save
from space1_model import METHODS
import pandas as pd
import numpy as np


def write(records, name):
    d = pd.DataFrame(records)
    save(
        OUT / (name + ".csv"),
        d.to_csv(index=False, lineterminator="\n", float_format="%.10g").encode(),
    )
    return d


def cuts(a):
    a["distance"] = pd.cut(
        a.X, [-np.inf, 30, 60, np.inf], right=False, labels=["near", "mid", "far"]
    )
    a["range5"] = pd.cut(
        a.X,
        [-np.inf, 30, 60, 90, 120, np.inf],
        right=False,
        labels=["0-30", "30-60", "60-90", "90-120", "120+"],
    )
    return a


def scores(z):
    return dict(
        n=len(z),
        mean=z.mean(),
        median=z.median(),
        p90=z.quantile(0.9),
        rmse=np.sqrt((z**2).mean()),
        within2=(z <= 2).sum(),
        over10=(z > 10).sum(),
        maximum=z.max(),
    )


def uncertainty(g):
    return dict(
        radius_mean=g.radius.mean(),
        radius_median=g.radius.median(),
        covered=(g.H <= g.radius).sum(),
        coverage90=(g.H <= g.radius).mean(),
    )


def main():
    r = cuts(pd.read_pickle(WORK / "refs.pkl"))
    a = cuts(pd.read_pickle(WORK / "cv.pkl"))
    t = pd.read_pickle(WORK / "sections.pkl")
    meta = json.loads((WORK / "pair.json").read_bytes())
    assert set(a.site) == set(r.site) == set(t.site) == set(DEV)
    assert len(a) == meta["valid"] and len(r) == t.reference.sum()
    for x in (a, r):
        x["subset"] = np.where(x.seq == "0058", "history", "new")
    a["heightpx"] = pd.cut(
        a.h,
        [0, 30, 60, 120, np.inf],
        right=False,
        labels=["<30", "30-60", "60-120", "120+"],
    )
    a["horizontal"] = pd.cut(
        a.u,
        [-np.inf, 640, 1280, np.inf],
        right=False,
        labels=["left", "center", "right"],
    )
    a["overlap_band"] = pd.cut(
        a.overlap, [-0.01, 0.01, 0.25, 2], right=False, labels=["<1%", "1-25%", "25%+"]
    )
    a["grid"] = np.floor(a.v / 180).clip(0, 5).astype(int) * 8 + np.floor(
        a.u / 240
    ).clip(0, 7).astype(int)
    s = []
    u = []
    dec = []
    factors = []
    grid = []

    def group(kind, key, g, ref):
        info = dict(group=kind, level=str(key))
        for method in METHODS:
            z = g[method]
            s.append(
                dict(
                    **info,
                    method=method,
                    ref=len(ref),
                    pairs=ref.matched.sum(),
                    **scores(z),
                    hit_rate=(z <= 2).mean(),
                    total_hit=(z <= 2).sum() / len(ref)
                )
            )
        u.append(dict(**info, n=len(g), **uncertainty(g)))
        if len(g):
            q = g[g.diag]
            total = (q.B**2).sum()
            z = dict(**info, n=len(q), total_sq=total)
            for k in ["det", "anchor", "surface", "road", "height", "axis"]:
                z[k + "_share"] = q[k + "_dot"].sum() / total if total > 0 else np.nan
                if k in ["det", "anchor", "surface"]:
                    z[k + "_mean"] = q[k + "_size"].mean()
                    z[k + "_median"] = q[k + "_size"].median()
            dec.append(
                dict(
                    **z,
                    px_vertical=q.perpx.median(),
                    px_horizontal=q.sidepx.median(),
                    vertical_offset_median_px=q.dv.abs().median(),
                    height_deviation_median=q.dz.abs().median(),
                    road_abs_median=q.road_proxy.abs().median(),
                    along_mae=q.along.mean(),
                    across_mae=q.across.mean(),
                    improved=(q.H < q.B).sum(),
                    mean_delta=(q.B - q.H).mean(),
                    p90_delta=(q.B - q.H).quantile(0.9)
                )
            )

    group("all", "all", a, r)
    for key in ["site", "distance", "range5", "kind", "occ", "trunc", "subset", "seq"]:
        for v, ref in r.groupby(key, observed=True):
            group(key, v, a[a[key] == v], ref)
    for (site, band), g in r.groupby(["site", "distance"], observed=True):
        group(
            "site_band",
            site + "_" + str(band),
            a[(a.site == site) & (a.distance == band)],
            g,
        )
    for key in [
        "edge",
        "heightpx",
        "horizontal",
        "overlap_band",
        "kind",
        "occ",
        "trunc",
    ]:
        for (band, v), g in a.groupby(["distance", key], observed=True):
            factors.append(
                dict(
                    band=band,
                    factor=key,
                    level=str(v),
                    n=len(g),
                    B=g.B.mean(),
                    H=g.H.mean(),
                    p90_B=g.B.quantile(0.9),
                    p90_H=g.H.quantile(0.9),
                    px_sens=g.perpx.median(),
                    det=g.det_size.mean(),
                    anchor=g.anchor_size.mean(),
                    surface=g.surface_size.mean(),
                )
            )
    for (site, i), g in a.groupby(["site", "grid"]):
        grid.append(
            dict(
                site=site,
                row=i // 8,
                col=i % 8,
                n=len(g),
                baseline=g.B.mean(),
                new=g.H.mean(),
                p90=g.H.quantile(0.9),
            )
        )
    ss = write(s, "metrics")
    uu = write(u, "radii")
    dd = write(dec, "components")
    write(factors, "strata")
    write(grid, "grid")
    write(t.rename(columns={"sequence": "seq"}), "sections")
    macro = []
    for method in METHODS:
        for axis in ("site", "seq"):
            g = ss[(ss.method == method) & (ss.group == axis)]
            assert (g.n > 0).all()
            macro.append(
                dict(
                    method=method,
                    unit=axis,
                    groups=len(g),
                    **{
                        k: g[k].mean()
                        for k in [
                            "mean",
                            "median",
                            "p90",
                            "rmse",
                            "hit_rate",
                            "total_hit",
                        ]
                    }
                )
            )
    print(write(macro, "equal_weight").round(4).to_string(index=False))
    print(
        ss[ss.group.isin(["all", "site", "distance"]) & ss.method.isin(["B", "H"])][
            [
                "level",
                "method",
                "ref",
                "n",
                "mean",
                "median",
                "p90",
                "hit_rate",
                "total_hit",
                "over10",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )
    print(
        uu[uu.group.isin(["all", "site", "distance"])].round(4).to_string(index=False)
    )
    print(
        dd[dd.group.isin(["all", "site", "distance"])][
            [
                "level",
                "det_share",
                "anchor_share",
                "surface_share",
                "height_share",
                "road_share",
                "px_vertical",
                "px_horizontal",
                "across_mae",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )
    meta.update(
        front_model=json.loads((WORK / "front.json").read_bytes())["model"],
        split=sha(HERE / "SPACE1_SPLIT.md"),
        partition=sha(OUT / "partition.csv"),
        development=json.loads((WORK / "folds.json").read_bytes()),
    )
    save(
        OUT / "receipt.json",
        (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode(),
    )


if __name__ == "__main__":
    main()
