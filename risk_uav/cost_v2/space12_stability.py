"""Descriptive sensitivity for *fixed* development predictions. Input is entirely public."""

from space3_motion import HERE, DEV, read, hashed, save, pd, np, threadpool_limits

S = HERE / "results/space10/sequences.csv"
PUBLIC = HERE / "results/space12"
PLAN = HERE / "SPACE12_PLAN.md"
PAIRS = [("K", "R"), ("K", "T"), ("K", "Y")] + [
    (m, "K") for m in ("KB", "Jm", "D", "A", "W", "Wbox", "Wdirect")
]
SEED = 20261225
N = 20000


def draws(panel):
    rng = np.random.default_rng(SEED)
    mat = np.zeros((N, len(panel)), np.int16)
    for site in DEV:
        j = np.flatnonzero(panel.site == site)
        n = len(j)
        mat[:, j] = rng.multinomial(n, np.full(n, 1 / n), size=N)
        assert (mat[:, j].sum(axis=1) == n).all()
    return mat


def run():
    a = read(S)
    panel = (
        a.loc[(a.band == "all") & (a.method == "K"), ["site", "seq"]]
        .sort_values(["site", "seq"])
        .reset_index(drop=True)
    )
    assert len(panel) == panel.seq.nunique() == 49 and set(panel.site) == set(DEV)
    samples = draws(panel)
    original = np.ones((1, 49))
    leave = np.stack([np.array(panel.site != s, float) for s in DEV])
    counts = np.vstack((original, leave, samples))
    rows = []
    sets = []
    concentration = []
    for band in ("all", "120+"):
        data = a[a.band == band]

        def series(m):
            g = panel.merge(
                data[data.method == m],
                on=["site", "seq"],
                how="left",
                validate="one_to_one",
            )
            return g[["n", "mean", "over", "over20", "maximum"]].fillna(0)

        initial = series("K")
        n = initial.n.to_numpy()
        assert n.sum() == (58946 if band == "all" else 5419)
        mtx = counts * n
        pooled = mtx.sum(axis=1)
        macro = np.zeros_like(mtx)
        valid = np.ones(len(counts), bool)
        for j, site in enumerate(DEV):
            indices = (panel.site == site).to_numpy()
            sub = mtx[:, indices]
            denom = sub.sum(axis=1)
            keep = denom > 0
            assert (~keep[1:5]).sum() == 1 and not keep[1 + j]
            valid &= keep | (np.arange(len(counts)) == 1 + j)
            macro[:, indices] = sub / np.maximum(1, denom)[:, None]
        macro /= np.where(
            (np.arange(len(counts)) >= 1) & (np.arange(len(counts)) <= 4), 3.0, 4.0
        )[:, None]
        assert np.allclose(macro[valid].sum(axis=1), 1.0)
        for m0 in sorted(set(k for pair in PAIRS for k in pair)):
            h = series(m0)
            assert h.n.equals(initial.n)
            for k in ("over", "over20"):
                val = h[k].to_numpy()
                order = np.argsort(-val, kind="stable")
                concentration.append(
                    dict(
                        method=m0,
                        band=band,
                        metric=k,
                        events=val.sum(),
                        with_events=(val > 0).sum(),
                        top_seq=panel.seq.iloc[order[0]],
                        top=val[order[0]],
                        top3=val[order[:3]].sum(),
                        top5=val[order[:5]].sum(),
                    )
                )
        for m, b in PAIRS:
            x, y = series(m), series(b)
            diff = x - y

            def maximum(g):
                return np.max((counts > 0) * g.maximum.to_numpy(), axis=1)

            avg = diff["mean"].to_numpy()
            v = dict(
                macro=macro @ avg,
                pooled=(mtx @ avg) / np.maximum(1, pooled),
                per1000=1000 * (counts @ diff.over.to_numpy()) / np.maximum(1, pooled),
                per1000_20=1000
                * (counts @ diff.over20.to_numpy())
                / np.maximum(1, pooled),
                maximum=maximum(x) - maximum(y),
            )
            for key, t in v.items():
                u = t[5:][valid[5:]]
                p, q, r = np.quantile(u, [0.025, 0.5, 0.975])
                rows.append(
                    dict(
                        method=m,
                        base=b,
                        band=band,
                        metric=key,
                        estimate=t[0],
                        valid=len(u),
                        lower=p,
                        median=q,
                        upper=r,
                        better=(u < -1.0e-9).sum(),
                        worse=(u > 1.0e-9).sum(),
                    )
                )
                for j, site in enumerate(DEV):
                    sets.append(
                        dict(
                            method=m,
                            base=b,
                            band=band,
                            metric=key,
                            omit=site,
                            n=int(pooled[j + 1]),
                            delta=t[j + 1],
                        )
                    )
    files = {}
    for key, values in [
        ("resample", rows),
        ("omit", sets),
        ("concentration", concentration),
    ]:
        path = PUBLIC / (key + ".csv")
        save(path, pd.DataFrame(values))
        files[key] = hashed(path)
    save(
        PUBLIC / "receipt.json",
        dict(
            tables=files,
            source=hashed(S),
            plan=hashed(PLAN),
            seed=SEED,
            replicates=N,
            sites=list(DEV),
            sequences=len(panel),
        ),
    )
    g = pd.DataFrame(rows)
    print(
        g[(g.method == "K") & g.metric.isin(["macro", "per1000", "per1000_20"])]
        .round(4)
        .to_string(index=False)
    )
    h = pd.DataFrame(sets)
    print(
        h[(h.method == "K") & (h.band == "120+")]
        .pivot(index=["base", "metric"], columns="omit", values="delta")
        .round(4)
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
