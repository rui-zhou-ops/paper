"""Paired coverage, whole matched segments, and a triage burden including unmatched predictions."""

from space3_eval import (
    KEY,
    HERE,
    read,
    hashed,
    save,
    xy,
    norm,
    sites,
    bands,
    SCOPE,
    pd,
    np,
    Path,
    json,
    sys,
    guard,
)
from space3_motion import DEV

PUBLIC = HERE / "results/space6"
RAD = ["H_Q1", "G_basic", "G_scale", "K_old", "KB_cond"] + [
    m + "_E" + str(i) for m in ["G", "K", "KB"] for i in range(5)
]


def verify(a, out):
    for m in ["H", "G", "K", "KB"]:
        a[m] = norm(xy(a, m) - a[["tx", "ty"]].to_numpy())
        assert np.isfinite(a[m]).equals(a.matched)
    inside = np.hypot(a.tx - a.cx, a.ty - a.cy) <= a.limit
    for i in range(5):
        h = "E" + str(i)
        for role in ("K", "KB"):
            assert not (
                (a.G <= a["G_" + h]) & (a[role] > a[role + "_" + h] + 1e-7)
            ).any()
    assert not (inside & (a.K <= a.K_E3) & (a.KB > a.KB_cond + 1e-7)).any()
    assert not ((a.H <= a.H_Q1) & (a.K > a.K_old + 1e-7)).any()
    save(out / "observations.csv", a)


def severity(g, name):
    m = name.split("_")[0]
    radius = g[name].to_numpy()
    y = g[m].to_numpy()
    r = y - radius
    assert np.all(radius > 0)
    path = pd.Series(r).groupby(g.path.to_numpy()).max()
    return dict(
        role=m,
        method=name,
        n=len(y),
        covered=(r <= 0).sum(),
        coverage=(r <= 0).mean(),
        radius=radius.mean(),
        p90=np.quantile(radius, 0.9),
        pinball=np.maximum(0.9 * r, -0.1 * r).mean(),
        excess=np.maximum(r, 0).mean(),
        over=(y > 10).sum(),
        outside10=((y > 10) & (r > 0)).sum(),
        paths=len(path),
        path_hits=(path <= 0).sum(),
        path_rate=(path <= 0).mean(),
    )


def marking(d, a):
    # Rank before joining outcomes. All detections, including those with no match,
    # enter each site's 5% quota. Ties broken deterministically.
    rows = []
    for name in RAD:
        m = name.split("_")[0]
        order = d.groupby("site")[name].rank(method="first", ascending=False)
        quota = np.floor(0.05 * d.groupby("site").tid.transform("size"))
        for rule, v in [("r10", d[name] > 10), ("top05", order <= quota)]:
            flags = d[KEY].copy()
            flags["flag"] = v
            b = flags.merge(
                a[KEY + [m, "X"]], on=KEY, how="left", validate="one_to_one"
            )
            for site, g in sites(b):
                marked = g.flag
                valid = g[m].notna()
                bad = g[m] > 10
                far = g.X >= 120
                rows.append(
                    dict(
                        method=name,
                        role=m,
                        rule=rule,
                        site=site,
                        predictions=len(g),
                        flagged=marked.sum(),
                        paired=valid.sum(),
                        flagged_paired=(valid & marked).sum(),
                        no_pair=(marked & ~valid).sum(),
                        over=bad.sum(),
                        caught=(bad & marked).sum(),
                        missed=(bad & ~marked).sum(),
                        kept_max=g.loc[~marked, m].max(),
                        far_over=(bad & far).sum(),
                        far_caught=(bad & far & marked).sum(),
                        over20=(g[m] > 20).sum(),
                        caught20=((g[m] > 20) & marked).sum(),
                    )
                )
    return pd.DataFrame(rows)


def run(prior, out):
    guard(out)
    lock = PUBLIC / "radius.json"
    assert json.loads(lock.read_bytes())["predictions"] == hashed(out / "radii.csv")
    d = read(out / "radii.csv")
    r = read(
        prior / "observations.csv",
        usecols=KEY + ["obj", "kind", "matched", "X", "tx", "ty"],
    )
    assert (
        set(d.site) == set(DEV) == set(r.site) and len(r) == 72525 and len(d) == 70232
    )
    u = r.merge(d, on=KEY, how="left", validate="many_to_one")
    assert u.matched.equals(u.path.notna()) and u.matched.sum() == 58946
    verify(u, out)
    a = u[u.matched].copy()
    rows = []
    for site, v in sites(a):
        for band, g in bands(v):
            for name in RAD:
                rows.append(dict(site=site, band=band, **severity(g, name)))
    t = pd.DataFrame(rows)
    paths = []
    for site, g in sites(d):
        n = (
            a[a.site.isin(g.site.unique())]
            .groupby("path")
            .size()
            .reindex(g.path.unique(), fill_value=0)
        )
        paths.append(
            dict(
                site=site,
                paths=len(n),
                unmatched=(n == 0).sum(),
                paired=(n > 0).sum(),
                singleton=(n == 1).sum(),
                observations=n.sum(),
            )
        )
    mark = marking(d, a)
    decision = {}
    for m in ["G_E3", "K_E3", "KB_E3", "K_E4"]:
        p = t[(t.site != "all") & (t.method == m)]
        decision[m] = dict(
            all_sites=bool((p[p.band == "all"].coverage >= 0.9).all()),
            far_sites=bool((p[p.band == "120+"].coverage >= 0.9).all()),
            whole_paths=bool((p[p.band == "all"].path_rate >= 0.9).all()),
        )
    tables = dict(coverage=t, paths=pd.DataFrame(paths), triage=mark)
    for name, x in tables.items():
        save(PUBLIC / (name + ".csv"), x)
    save(
        PUBLIC / "receipt.json",
        dict(
            lock=hashed(lock),
            methods=RAD,
            decision=decision,
            references=hashed(prior / "observations.csv"),
            tables={k: hashed(PUBLIC / (k + ".csv")) for k in tables},
        ),
    )
    print(
        t[(t.site == "all") & (t.band == "all")][
            [
                "method",
                "coverage",
                "radius",
                "pinball",
                "path_rate",
                "over",
                "outside10",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )
    print(decision)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
