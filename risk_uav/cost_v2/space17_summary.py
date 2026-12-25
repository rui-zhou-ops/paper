"""Export anonymous counts and extremal intervals only."""

from space16_data import *
import os


def main(root):
    b = root / "space17"
    pub = Path(os.environ.get("SPACE17_EXPORT", HERE / "results/space17"))

    def dump(name, rows):
        t = pd.DataFrame(rows)
        assert not {
            "path",
            "seq",
            "obj",
            "tx",
            "ty",
            "frame",
            "stamp",
            "label",
            "answer",
        } & set(t)
        save(pub / (name + ".csv"), t)

    q = read(b / "support.csv")
    assert len(q) == 1141 and q.path.is_unique and set(q.site) == set(DEV)
    for f in ("transport", "packets"):
        q = q.merge(
            read(b / (f + ".csv")), on=["site", "path", "mixed"], validate="one_to_one"
        )
    assert len(q) == 1141 and (q.hi >= q.lo).all() and (q.calls4 <= 2000).all()
    assert (
        (q.plain >= q.signed).all()
        and (q.signed >= q.bridge).all()
        and (q.bridge >= q.dual4_lo).all()
    )
    for i in (3, 4, 5):
        assert ((q[f"opt{i}_lo"] >= 1000) == (q.kappa > i)).all()
        assert ((q[f"opt{i}_hi"] >= 1000) == (q.kappa > i)).all()
    e = q[q.kappa > 3]
    assert len(e) == 113 and (e.packs == e.kappa).all() and e.full.eq(1).all()
    assert (q.hi >= q.lo).all()
    groups = (
        [("all", q)]
        + list(q.groupby("site"))
        + [
            ("single", q[q.mixed == 0]),
            ("multi", q[q.mixed == 1]),
            ("long", q[(q.n > 4) & (q.lo >= 1000)]),
            ("over10", q[q.lo > 10**7]),
        ]
    )
    counts = []
    methods = []
    for s, d in groups:
        row = dict(
            group=s,
            paths=len(d),
            paired=d.n.sum(),
            quads=d.quads.sum(),
            short=d.triv.sum(),
            median_tail=d.rest4.median(),
            p95_tail=d.rest4.quantile(0.95),
        )
        for k in range(7):
            row[f"k{k}"] = (d.kappa == k).sum()
        counts.append(row)
        for k in [
            "uniform",
            "chord",
            "tight",
            "dual2",
            "dual3",
            "dual4",
            "dual5",
            "opt3",
            "opt4",
            "opt5",
        ]:
            l, u = d[k + "_lo"], d[k + "_hi"]
            assert (l <= u).all()
            r = dict(group=s, method=k, lower_max_um=l.max(), upper_max_um=u.max())
            for t in (1000, 10000, 100000):
                assert (u < t).sum() == (l < t).sum()
                r[f"lt{t}um"] = (u < t).sum()
            methods.append(r)
    dump("sizes", counts)
    dump("accuracy", methods)
    dump(
        "packings",
        [
            dict(kappa=k, must=a, disjoint=u, count=len(d))
            for (k, a, u), d in e.groupby(["kappa", "need", "packs"])
        ],
    )
    dump(
        "certified",
        [
            dict(
                group=s,
                method=m,
                max_bound_um=d[m].max(),
                **{f"lt{t}um": (d[m] < t).sum() for t in (1000, 10000, 100000)},
            )
            for s, d in groups
            for m in ["plain", "signed", "bridge"]
        ],
    )
    w = read(b / "windows.csv")
    assert set(q.path) == set(w.path) and w.path.is_unique
    assert (w.gap4 == 0).all() and (w.tiny == 0).all() and (w.alternative == 0).all()
    z = read(b / "sweep.csv").merge(
        read(b / "transition.csv"),
        on=["path", "site"],
        suffixes=["", "2"],
        validate="one_to_one",
    )
    assert set(z.path) == set(q.loc[q.hi > 5000000, "path"])
    assert (z.mm_windows > 0).sum() == 1
    r = z[z.mm_windows > 0].iloc[0]
    u = q[q.path == r.path].iloc[0]
    knots = read(b / "knots.csv")
    assert list(knots.k) == list(range(10))
    assert (knots.gap_upper.iloc[1:] <= 3).all()
    assert (z[z.mm_windows == 0].omega_hi <= 9).all()
    assert z.wide2.sum() == z.local42.sum() + 1
    assert r.wide2 - r.local42 == 1
    assert u.hi - u.lb4 <= 2709
    agg = []
    for s in ["all", *sorted(DEV)]:
        a = w if s == "all" else w[w.site == s]
        t = z if s == "all" else z[z.site == s]
        v = {k: a[k].sum() for k in ("windows", "visited", "small", "q2", "q3", "q4")}
        j = {
            k: t[k].sum()
            for k in (
                "probes",
                "mm_windows",
                "full",
                "wide",
                "local4",
                "wide2",
                "local42",
            )
        }
        agg.append(dict(group=s, **v, **j))
    dump("windows", agg)
    dump(
        "transition",
        [
            dict(
                omega_lo=z.omega_lo.max(),
                omega_hi=z.omega_hi.max(),
                other_hi=z[z.mm_windows == 0].omega_hi.max(),
                zero_lo=u.opt4_lo,
                zero_hi=u.opt4_hi,
                positive_hi=knots.gap_upper.iloc[1:].max(),
                suffices_at_5=10,
                t1=9226878,
                t2=9229582,
            )
        ],
    )
    print(pd.DataFrame(counts).to_string(index=False))
    print(pd.DataFrame(agg).to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
