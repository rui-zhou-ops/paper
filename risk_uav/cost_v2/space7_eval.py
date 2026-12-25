"""Cross-check independent witnesses and publish only intersection-level diagnostics."""

from space7_witness import (
    analytic,
    SCENARIOS,
    TOL,
    load,
    PUBLIC,
    read,
    hashed,
    save,
    xy,
    norm,
    Path,
    pd,
    np,
    json,
    sys,
    guard,
)
from itertools import combinations


def tests():
    rng = np.random.default_rng(20261225)
    for n in range(1, 15):
        t = np.cumsum(rng.uniform(0.021, 0.32, n))
        y = 14 * rng.normal(size=(n, 2))
        for row, (s, v, a) in zip(analytic(y, t), SCENARIOS):
            spans = []
            for i, k in combinations(range(n), 2):
                spans.append((i, k, (norm(y[k] - y[i]) - v * (t[k] - t[i])) / 2))
            for i, j, k in combinations(range(n), 3):
                l = t[j] - t[i]
                r = t[k] - t[j]
                err = norm(y[j] - (r * y[i] + l * y[k]) / (r + l))
                spans.append((i, k, (err - 0.5 * a * l * r) / 2))
            assert abs(max([0] + [v for i, k, v in spans]) - row["lower"]) < 1.0e-8
            for cutoff in (2, 10, 20):
                dp = [0]
                for j in range(n):
                    dp.append(
                        max(
                            [dp[-1]]
                            + [
                                1 + dp[i]
                                for i, k, v in spans
                                if j == k and v > cutoff + TOL
                            ]
                        )
                    )
                assert dp[-1] == row["count" + str(cutoff)]
    print("Brute force witnesses and dynamic programming agree.")


def groups(x):
    yield "all", x
    yield from x.groupby("site")


def run(prior, risk, out):
    tests()
    guard(out)
    _, u = load(prior, risk)
    w = read(out / "witness.csv")
    b = read(out / "tight.csv").set_index("path")
    h = read(out / "hard.csv")
    c = read(out / "final.csv")
    w0 = w[(w.group == "fixed") & (w.band == "all") & (w.scenario == "main")].set_index(
        "path"
    )
    assert (w0.lower <= b.ub.reindex(w0.index) + 1e-7).all()
    b["lb"] = np.maximum(b.lb, w0.lower.reindex(b.index) - 1e-7)
    assert (b.lb <= b.ub).all()
    assert (c.lb == c.ub).all() and c.mixed.all()
    u["err"] = norm(xy(u, "K") - u[["tx", "ty"]].to_numpy())
    z = h[(h.method == "K") & (h.group == "paired")].set_index("path")
    b["in_cap"] = (z.vmax <= 30) & (z.amax <= 8)
    b["error"] = u.groupby("path").err.max()
    assert (b.loc[b.in_cap, "lb"] <= b.loc[b.in_cap, "error"] + 1.0e-6).all()
    for k in (10, 20):
        assert set(b[b.lb > k].index) == set(c[c.threshold == k].path)
        cnt = c.loc[c.threshold == k].set_index("path")
        b["opt" + str(k)] = cnt.lb.reindex(b.index, fill_value=0)
        b["act" + str(k)] = u.err.gt(k).groupby(u.path).sum()
        assert (
            b.loc[b.in_cap, "opt" + str(k)] <= b.loc[b.in_cap, "act" + str(k)]
        ).all()
    tabs = {k: [] for k in ("witness", "motion", "certificates")}
    for (group, band, scenario), g in w.groupby(["group", "band", "scenario"]):
        for site, q in groups(g):
            tabs["witness"].append(
                dict(
                    group=group,
                    band=band,
                    scenario=scenario,
                    site=site,
                    n=q.n.sum(),
                    paths=len(q),
                    pair=q.pair.max(),
                    triple=q.triple.max(),
                    lower=q.lower.max(),
                    **{k: q[k].sum() for k in ("count2", "count10", "count20")},
                    **{"paths" + str(k): (q.lower > k + TOL).sum() for k in (2, 10, 20)}
                )
            )
    for (group, m), g in h.groupby(["group", "method"]):
        for site, q in groups(g):
            v = q.vmax > 30
            a = q.amax > 8
            tabs["motion"].append(
                dict(
                    group=group,
                    method=m,
                    site=site,
                    n=q.n.sum(),
                    paths=len(q),
                    speed=v.sum(),
                    accel=a.sum(),
                    either=(v | a).sum(),
                    max_speed=q.vmax.max(),
                    max_accel=q.amax.max(),
                )
            )
    for site, g in groups(b):
        for kind, q in [("all", g), ("multiple", g[g.mixed]), ("single", g[~g.mixed])]:
            r = dict(
                site=site,
                kind=kind,
                n=q.n.sum(),
                paths=len(q),
                lower=q.lb.max(),
                upper=q.ub.max(),
                maxgap=(q.ub - q.lb).max(),
                forced2=(q.lb > 2).sum(),
                possible2=(q.ub > 2).sum(),
                k_valid=q.in_cap.sum(),
            )
            for k in (10, 20):
                f = str(k)
                r.update(
                    {
                        "forced" + f: (q.lb > k).sum(),
                        "possible" + f: (q.ub > k).sum(),
                        "min" + f: q["opt" + f].sum(),
                        "k" + f: q["act" + f].sum(),
                        "min_valid" + f: q.loc[q.in_cap, "opt" + f].sum(),
                        "k_valid" + f: q.loc[q.in_cap, "act" + f].sum(),
                    }
                )
            tabs["certificates"].append(r)
    hashes = {}
    for key, data in tabs.items():
        p = PUBLIC / (key + ".csv")
        save(p, pd.DataFrame(data))
        hashes[key] = hashed(p)
    save(
        PUBLIC / "receipt.json",
        dict(
            tables=hashes,
            chain=hashed(PUBLIC / "finish.json"),
            lp_failures=int(c.lp_status.ne(0).sum()),
            mip_failures=int(c.mip_status.ne(0).sum()),
            cases=len(c),
        ),
    )
    print(pd.DataFrame(tabs["certificates"]).round(4).to_string(index=False))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
