"""Direction errors and motion in pre-existing camera segments."""

from space9_fit import *
from space3_eval import evaluation, pair, decision, publish, bands, sites, SCOPE


def direction(d, q):
    # Binning uses tracker geometry from all predictions, including unmatched.
    theta = np.degrees(np.unwrap(np.arctan2(d.axis_y, d.axis_x)))
    span = pd.Series(theta).groupby(d.path).agg(lambda v: v.max() - v.min())
    assert span.max() < 180.0
    a = q[q.matched].copy()
    a["turn"] = a.path.map(span)
    rows = []
    for site, v in sites(a):
        for band, g in bands(v, SCOPE):
            for tag, h in [
                ("all", g),
                ("under2", g[g.turn < 2]),
                ("2to10", g[g.turn.between(2, 10, inclusive="left")]),
                ("10plus", g[g.turn >= 10]),
            ]:
                if h.empty:
                    continue
                u = xy(h, "axis")
                for m in ["K", "Y", "A", "Av", "A6", "A15", "Asep", "AB"]:
                    e = xy(h, m) - h[["tx", "ty"]].to_numpy()
                    signed = (e * u).sum(axis=1)
                    across = e[:, 0] * u[:, 1] - e[:, 1] * u[:, 0]
                    rows.append(
                        dict(
                            site=site,
                            band=band,
                            span=tag,
                            method=m,
                            n=len(h),
                            paths=h.path.nunique(),
                            radial=np.abs(signed).mean(),
                            transverse=np.abs(across).mean(),
                            avg=h[m].mean(),
                            sq_radial=(signed**2).mean(),
                            sq_transverse=(across**2).mean(),
                            mse=(h[m] ** 2).mean(),
                            long=h.long.mean(),
                            short=h.short.mean(),
                            over=(h[m] > 10).sum(),
                            hit=(h[m] <= 2).sum(),
                        )
                    )
    return pd.DataFrame(rows)


def run(prior, out):
    guard(out)
    p = PUBLIC / "solver.json"
    assert json.loads(p.read_bytes())["positions"] == hashed(out / "positions.csv")
    d = read(out / "positions.csv")
    q = pair(d, prior, METHODS)
    save(out / "observations.csv", q)
    t = evaluation(q, d, METHODS, "K", METHODS)
    t["directions"] = direction(d, q)
    a = t["position"]
    b = a[(a.band == "120+") & (a.site != "all")].pivot(
        index="site", columns="method", values="mean"
    )
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(p),
            references=hashed(prior / "observations.csv"),
            primary="A",
            baseline="K",
            decision={b: decision(t, "A", b) for b in BASE if b != "KB"},
            far_sites=bool((b.A <= b.K).all()),
            bounded=decision(t, "AB", "KB"),
        ),
    )
    print(b.T.round(4))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
