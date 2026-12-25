"""Retrospective direction and path-group diagnostics. No model adjustment."""

from space3_eval import (
    PUBLIC,
    KEY,
    hashed,
    read,
    save,
    xy,
    norm,
    Path,
    pd,
    np,
    sys,
    sites,
    bands,
    SCOPE,
    HERE,
)


def main(folder):
    q = read(folder / "observations.csv")
    u = q[q.matched].copy()
    d = pd.read_pickle(HERE.parents[1] / "private_review/space1/cv.pkl")
    assert len(u) == len(d) == 58946
    a = u.merge(
        d[
            KEY
            + ["dx", "dy", "sens", "across", "surface_size", "anchor_size", "det_size"]
        ],
        on=KEY,
        how="left",
        validate="one_to_one",
    )
    assert a.sens.notna().all() and (a.sens > 0).all()
    ray = -a[["dx", "dy"]].to_numpy() / a.sens.to_numpy()[:, None]
    assert np.max(abs(norm(ray) - 1)) < 1e-8
    ref = a[["tx", "ty"]].to_numpy()
    stats = []
    for method in ["H", "R", "T", "TA"]:
        err = xy(a, method) - ref
        a["dot"] = np.sum(err * ray, axis=1)
        a["perp"] = abs(err[:, 1] * ray[:, 0] - err[:, 0] * ray[:, 1])
        a["ex"], a["ey"] = err.T
        assert np.max(abs(np.hypot(a["dot"], a.perp) - a[method])) < 1e-6
        if method == "H":
            assert np.max(abs(a.perp - a.across)) < 1e-5
        for site, v in sites(a):
            for band, g in [*bands(v, SCOPE), ("over10", v[v[method] > 10])]:
                group = ["path", "obj"]
                use = g.groupby(group).frame.transform("size") >= 5
                h = g[use]
                e = h[["ex", "ey"]].to_numpy()
                mu = h.groupby(group)[["ex", "ey"]].transform("mean").to_numpy()
                E, A, B = (np.sum(z * z) for z in (e, mu, e - mu))
                assert abs(E - A - B) < 1e-6
                stats.append(
                    dict(
                        method=method,
                        site=site,
                        band=band,
                        n=len(g),
                        signed=g["dot"].mean(),
                        negative=(g["dot"] < 0).sum(),
                        perp=g.perp.mean(),
                        det=g.det_size.mean(),
                        anchor=g.anchor_size.mean(),
                        surface=g.surface_size.mean(),
                        n5=len(h),
                        groups=h.groupby(group).ngroups,
                        energy=E,
                        offset=A,
                        within=B,
                        fraction=A / E if E else np.nan,
                    )
                )
    t = pd.DataFrame(stats)
    save(PUBLIC / "direction.csv", t)
    save(
        PUBLIC / "diagnosis.json",
        dict(
            primary=hashed(PUBLIC / "receipt.json"),
            direction=hashed(PUBLIC / "direction.csv"),
        ),
    )
    print(
        t[(t.method.isin(["R", "T"])) & ((t.band == "120+") | (t.site == "all"))]
        .round(4)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
