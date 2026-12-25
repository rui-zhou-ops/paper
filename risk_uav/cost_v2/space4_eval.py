"""Score terrain plus motion and separate incremental errors without replacing failures."""

from space3_eval import (
    HERE,
    KEY,
    read,
    hashed,
    save,
    xy,
    norm,
    sites,
    bands,
    SCOPE,
    decision,
    evaluation,
    publish,
    pair,
    Path,
    pd,
    np,
    json,
    sys,
    guard,
)

PUBLIC = HERE / "results/space4"
CORE = ["H", "R", "T", "TA", "L", "J", "J25", "J50", "Ju", "Jv", "Jm", "Ps", "Ss"]
METHODS = CORE + ["P", "S", "Lfix", "L25", "L50", "HL"]


def direction(q):
    old = pd.read_pickle(HERE.parents[1] / "private_review/space1/cv.pkl")
    g = q[q.matched].merge(
        old[KEY + ["dx", "dy", "sens"]], on=KEY, how="left", validate="one_to_one"
    )
    assert len(g) == 58946
    axis = -g[["dx", "dy"]].to_numpy() / g.sens.to_numpy()[:, None]
    assert np.max(abs(norm(axis) - 1)) < 1e-7
    rows = []
    for m in CORE:
        e = xy(g, m) - g[["tx", "ty"]].to_numpy()
        g["signed"] = (e * axis).sum(1)
        g["perp"] = abs(e[:, 1] * axis[:, 0] - e[:, 0] * axis[:, 1])
        assert np.max(abs(np.hypot(g.signed, g.perp) - g[m])) < 1e-6
        for site, v in sites(g):
            for band, z in bands(v, SCOPE):
                rows.append(
                    dict(
                        site=site,
                        band=band,
                        method=m,
                        n=len(z),
                        signed=z.signed.mean(),
                        negative=(z.signed < 0).sum(),
                        along=z.signed.abs().mean(),
                        perp=z.perp.mean(),
                        mass4=z.mass4.mean(),
                        none4=(z.mass4 == 0).sum(),
                        none2=(z.local_mass == 0).sum(),
                        terrain=z.offset4.mean(),
                    )
                )
    return pd.DataFrame(rows)


def changes(q):
    a = q[q.matched]
    rows = []
    for s, z in sites(a):
        for b, g in bands(z, SCOPE):
            for before, after in [
                ("R", "T"),
                ("T", "J"),
                ("TA", "J"),
                ("L", "J"),
                ("H", "J"),
            ]:
                for cut in (10, 20, 40):
                    v = g[before] > cut
                    w = g[after] > cut
                    rows.append(
                        dict(
                            site=s,
                            band=b,
                            source=before,
                            result=after,
                            threshold=cut,
                            n=len(g),
                            before=v.sum(),
                            after=w.sum(),
                            both=(v & w).sum(),
                            fixed=(v & ~w).sum(),
                            new=(~v & w).sum(),
                            hit=((g[after] <= 2) & (g[before] > 2)).sum(),
                            lost=((g[before] <= 2) & (g[after] > 2)).sum(),
                        )
                    )
    return pd.DataFrame(rows)


def run(prior, out):
    guard(out)
    p = PUBLIC / "solver.json"
    assert hashed(out / "positions.csv") == json.loads(p.read_bytes())["positions"]
    d = read(out / "positions.csv")
    q = pair(d, prior, METHODS)
    save(out / "observations.csv", q)
    t = evaluation(q, d, METHODS, "T", CORE)
    t["direction"] = direction(q)
    t["change"] = changes(q)
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(p),
            primary="J",
            baseline="T",
            references=hashed(prior / "observations.csv"),
            decision={b: decision(t, "J", b) for b in ["H", "R", "T", "TA"]},
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
