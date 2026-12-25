"""Additional post hoc ray swaps and depth-matched control sensitivity."""

from space13_audit import (
    geometry,
    Path,
    sys,
    read,
    PUBLIC,
    save,
    np,
    pd,
    WORK,
    KEY,
    guard,
)


def run(prior, out):
    guard(out)
    d = read(out / "support.csv")
    # The earlier local audit export reuses Y for observation error. Restore native ordinate.
    d["Y"] = (
        d[KEY]
        .merge(
            pd.read_pickle(WORK / "paired.pkl")[KEY + ["Y"]],
            on=KEY,
            how="left",
            validate="one_to_one",
        )
        .Y
    )
    d = geometry(d, out, prior)
    assert np.isfinite(d.ray_l).all()
    save(out / "rays.csv", d[KEY + ["ray_l", "ray_ll"]])
    rows = []
    flags = (d.cross > 0.5) | (d.floor_gap.abs() > 1) | (d.time > 0.5)
    for site, h in [("all", d), *d.groupby("site")]:
        f = flags.loc[h.index]
        for group, g in [
            ("all", h),
            ("cross", h[h.cross > 0.5]),
            ("not_cross", h[h.cross <= 0.5]),
            ("flag", h[f]),
            ("quiet", h[~f]),
            ("quiet_far", h[~f & h.far]),
            ("mixed", h[h.mixed]),
            ("single", h[~h.mixed]),
        ]:
            if not len(g):
                continue
            for method in ["K", "Y_err", "Y_box", "Y_center", "ray_l", "ray_ll"]:
                a = g[method]
                rows.append(
                    dict(
                        site=site,
                        group=group,
                        method=method,
                        n=len(g),
                        mean=a.mean(),
                        peak=a.max(),
                        over10=(a > 10).sum(),
                        over20=(a > 20).sum(),
                        persist10=((a > 10) & (g.K > 10)).sum(),
                        persist20=((a > 20) & (g.K > 20)).sum(),
                    )
                )
    save(PUBLIC / "rays.csv", pd.DataFrame(rows))
    rows = []
    for t in [10, 20]:
        b = d[(d.K > t) & (d.control >= 0)]
        c = d.loc[b.control.astype(int)].copy()
        c["original"] = c.index
        c.index = b.index
        for gap in [5, 10]:
            ok = abs(b.X - c.X) <= gap
            for role, g in [("tail", b[ok]), ("control", c[ok])]:
                rows.append(
                    dict(
                        threshold=t,
                        gap=gap,
                        role=role,
                        n=len(g),
                        unique=g.original.nunique() if role == "control" else len(g),
                        tracks=len(g[["seq", "obj"]].drop_duplicates()),
                        cross=(g.cross > 0.5).sum(),
                        bottom=(g.floor_gap.abs() > 1).sum(),
                        strong3=((g.a3 == 0) & (g.l3 >= 5)).sum(),
                        strong6=((g.a6 == 0) & (g.l6 >= 5)).sum(),
                    )
                )
    save(PUBLIC / "matched.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
