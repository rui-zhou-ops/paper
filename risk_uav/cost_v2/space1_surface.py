"""Post hoc low-return check using only the same first scans, never a model input."""

from space1_ground import catalog, index, cloud, WORK, DEV, Path, sys, json
from space1_summary import write, cuts, np, pd


def returns(src):
    idx = index(src)
    planes = json.loads((WORK / "planes.json").read_bytes())
    done = set()
    rows = []
    for key, rr in catalog(src).items():
        seq = key.split("_")[1]
        if seq in done:
            continue
        done.add(seq)
        p, digest = cloud(src, rr[0], idx)
        assert digest == planes[seq]["cloud"] and planes[seq]["site"] in DEV
        x, y, z = p.T
        a, c, d = planes[seq]["coef"]
        v = z - a * x - c * y - d
        ok = (x > 0) & (abs(v) <= 1.5)
        # Fixed 5 x 3 m tiles, count how many distinct square metres contain returns.
        t = pd.DataFrame(
            dict(
                i=x[ok] // 5,
                j=y[ok] // 3,
                sub=(x[ok] // 1 % 5) * 3 + (y[ok] // 1 % 3),
                res=v[ok],
            )
        )
        grouped = t.groupby(["i", "j"])
        q = grouped.res.quantile([0.20, 0.25, 0.75]).unstack()
        q["points"] = grouped.size()
        q["bins"] = grouped["sub"].nunique()
        q["iqr"] = q[0.75] - q[0.25]
        q["seq"] = seq
        q["low"] = q[0.2]
        rows.append(q.reset_index()[["seq", "i", "j", "points", "bins", "iqr", "low"]])
    assert len(done) == 49
    return pd.concat(rows, ignore_index=True)


def check(src):
    tiles = returns(src)
    a = cuts(pd.read_pickle(WORK / "cv.pkl"))
    assert set(a.site) == set(DEV)
    a["i"] = a.X // 5
    a["j"] = a.Y // 3
    g = a.merge(tiles, on=["seq", "i", "j"], how="left", validate="many_to_one")
    g["usable"] = (g.points >= 10) & (g.bins >= 3) & (g.iqr <= 0.2)
    g["any_point"] = g.points.notna()
    g["abs_gap"] = (g.low - g.road_proxy).abs()
    out = []
    for subset, h in [("all", g)] + list(g.groupby("site")):
        for label, b in h.groupby("range5", observed=True):
            p = b[b.usable]
            out.append(
                dict(
                    site=subset,
                    band=label,
                    n=len(b),
                    any_point=int(b.any_point.sum()),
                    supported=len(p),
                    tiles=len(p.drop_duplicates(["seq", "i", "j"])),
                    sequences=p.seq.nunique(),
                    low_median=p.low.median(),
                    box_bottom_median=p.road_proxy.median(),
                    median_abs_gap=p.abs_gap.median(),
                    supported_H=p.H.mean(),
                    unsupported_H=b[~b.usable].H.mean(),
                )
            )
    print(write(out, "surface_check").round(3).to_string(index=False))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
