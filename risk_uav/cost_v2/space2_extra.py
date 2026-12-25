"""Post hoc fallback and track diagnostics, never inputs to the prespecified analysis."""

from space2_summary import (
    OLD,
    WORK,
    OUT,
    sha,
    write,
    dump,
    pd,
    np,
    json,
    cuts,
    position,
    uncertainty,
    keys,
)
from pathlib import Path
import sys


def blend(t):
    w = t.local_mass.to_numpy()
    assert np.all(w >= 0)
    t["influence"] = w / (1.0 + w)
    for m, c in [("F", (w > 0).astype(float)), ("M", 0.5), ("R", t.influence)]:
        for axis in ["_x", "_y"]:
            t[m + axis] = t["H" + axis] + c * (t["S" + axis] - t["H" + axis])
    step = np.hypot(t.R_x - t.H_x, t.R_y - t.H_y)
    for j in [1, 3]:
        t[f"R_Q{j}"] = t[f"H_Q{j}"] + step
    return t


def main(folder):
    a = blend(cuts(pd.read_pickle(WORK / "cv.pkl")))
    hist = pd.read_csv(
        folder / "development_reference_check.csv", dtype={"site": str, "seq": str}
    )
    assert len(hist) == 72525 and hist.matched.sum() == len(a) == 58946
    ident = ["site", "seq", "obj"]
    idx = ident + ["frame"]
    q = a[idx].merge(hist, on=idx, how="left", validate="one_to_one")
    assert np.allclose(q.tx, a.tx, atol=1.0e-6, rtol=0) and np.allclose(
        q.ty, a.ty, atol=1.0e-6, rtol=0
    )
    for role in ["F", "M", "R"]:
        a[role] = np.hypot(a[role + "_x"] - a.tx, a[role + "_y"] - a.ty)
    for j in [1, 3]:
        assert ((a.H > a[f"H_Q{j}"]) | (a.R <= a[f"R_Q{j}"] + 1.0e-8)).all()
    assert np.allclose(
        a.loc[a.local_mass == 0, "R"], a.loc[a.local_mass == 0, "H"], atol=1.0e-6
    )
    assert (a.R <= (1 - a.influence) * a.H + a.influence * a.S + 1.0e-6).all()
    ref = cuts(hist)
    nr = {(s, b): len(g) for s, b, g in keys(ref)}
    pos = []
    cal = []
    for site, band, g in keys(a):
        for k in ["M", "F", "R"]:
            pos.append(dict(site=site, band=band, **position(g, nr[site, band], k)))
        for j in [1, 3]:
            cal.append(dict(site=site, band=band, **uncertainty(g, "R", j)))
    extra = write(pos, "fallback")
    write(cal, "containment")
    print(
        extra[extra.band.isin(["all", "120+"])]
        .pivot(
            index=["site", "band"], columns=["method"], values=["mean", "p90", "over"]
        )
        .round(4)
    )
    units = []
    ends = (
        hist.sort_values("frame")
        .groupby(ident)
        .agg(
            sx=("tx", "first"), sy=("ty", "first"), ex=("tx", "last"), ey=("ty", "last")
        )
    )
    long = np.hypot(ends.ex - ends.sx, ends.ey - ends.sy) >= 35
    for site, b in [("all", a)] + list(a.groupby("site")):
        long_idx = long[long].index
        for name, g in [
            ("all", b),
            ("ge35", b[pd.MultiIndex.from_frame(b[ident]).isin(long_idx)]),
            ("120+", b[b.X >= 120]),
        ]:
            for kind, cols in [("track", ident), ("seq", ["site", "seq"])]:
                z = g.groupby(cols)[["H", "S", "R", "M", "F"]].mean()
                for m in z.columns:
                    units.append(
                        dict(
                            site=site,
                            band=name,
                            unit=kind,
                            method=m,
                            n=len(g),
                            units=len(z),
                            mean=z[m].mean(),
                            improved=(z[m] < z.H - 1.0e-8).sum(),
                            worse=(z[m] > z.H + 1.0e-8).sum(),
                        )
                    )
    write(units, "units")
    a.to_pickle(WORK / "extra.pkl")
    dump(
        OUT / "extra.json",
        dict(
            plan=sha(OUT.parents[1] / "SPACE2_EXTRA.md"),
            primary=sha(OUT / "receipt.json"),
            tables={
                s: sha(OUT / s)
                for s in ["fallback.csv", "containment.csv", "units.csv"]
            },
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
