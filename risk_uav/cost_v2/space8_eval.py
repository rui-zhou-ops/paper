"""Four development intersections only. Score the frozen correction."""

from space8_bias import *
from space3_eval import pair, evaluation, decision, publish, sites, bands, SCOPE


def diagnosis(q):
    rows = []
    for site, g in sites(q[q.matched]):
        for label, z in bands(g, SCOPE):
            axis = xy(z, "axis")
            truth = z[["tx", "ty"]].to_numpy()
            signed = lambda m: ((xy(z, m) - truth) * axis).sum(axis=1)
            g0 = signed("G")
            for m in ["D", "Dbase", "Dframe", "Dfull", "Dmeter", "G", "K", "DQ", "DB"]:
                a = signed(m)
                delta = g0 - a
                rows.append(
                    dict(
                        site=site,
                        band=label,
                        method=m,
                        n=len(z),
                        mean_change=delta.mean(),
                        correction=abs(delta).mean(),
                        bias=a.mean(),
                        absolute=abs(a).mean(),
                        sq_gain=(g0 * g0 - a * a).mean(),
                        alignment=2 * (g0 * delta).mean(),
                        penalty=(delta * delta).mean(),
                        same_direction=(g0 * delta > 1.0e-9).sum(),
                        improved=(abs(g0) > abs(a) + 1e-7).sum(),
                        worse=(abs(g0) < abs(a) - 1e-7).sum(),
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
    t["direction"] = diagnosis(q)
    a = t["position"]
    b = a[(a.band == "120+") & (a.site != "all")].pivot(
        index="site", columns="method", values="mean"
    )
    strict = {m: bool((b.D <= b[m]).all()) for m in ["K", "G"]}
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(p),
            references=hashed(prior / "observations.csv"),
            primary="D",
            baseline="K",
            decision={b: decision(t, "D", b) for b in BASE if b != "KB"},
            far_sites=strict,
            bounded=decision(t, "DB", "KB"),
        ),
    )
    print(b.T.round(4))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
