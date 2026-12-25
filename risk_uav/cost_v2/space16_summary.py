"""Sanitized road-parameter aggregates. No vehicle identifiers or coordinates."""

from space16_data import *
import os
from collections import Counter
from itertools import groupby


def dump(name, rows):
    d = pd.DataFrame(rows)
    assert not {"path", "obj", "frame", "seq", "stamp", "tx", "ty", "label"} & set(d)
    save(Path(os.environ.get("SPACE16_EXPORT", PUB)) / (name + ".csv"), d)
    print(name, len(d))


def compose(profiles):
    x = [0]
    for q in profiles:
        a = list(map(int, q.split()))
        y = [10**7] * (len(a) + len(x) - 1)
        for i, v in enumerate(x):
            for j, z in enumerate(a):
                y[i + j] = min(y[i + j], v + z)
        x = y
    return x


def groups(x):
    yield "all", x
    for s, u in x.groupby("site"):
        yield s, u
    yield "without10", x[x.site != "10"]
    yield "single", x[x.mixed == 0]
    yield "multi", x[x.mixed == 1]


def main(root):
    base = root / "space16"
    tdata = read(base / "fine.csv")
    assert tdata.path.is_unique and len(tdata) == 1141 and set(tdata.site) == set(DEV)
    tdata["gl"] = np.maximum(0, tdata.all_lo - tdata.triple_hi)
    tdata["gu"] = np.maximum(0, tdata.all_hi - tdata.triple_lo)
    assert (tdata.gl <= tdata.gu).all()
    gap = []
    for group, d in groups(tdata):
        r = dict(
            group=group,
            paths=len(d),
            paired=d.n.sum(),
            triples=d.triples.sum(),
            positive_min=(d.gl > 0).sum(),
            max_lo=d.gl.max() / 1e6,
            max_hi=d.gu.max() / 1e6,
            max_joint_upper=d.all_hi.max() / 1e6,
        )
        for cm in [1, 10, 50, 100]:
            lo = (d.gl >= cm * 10000).sum()
            assert lo == (d.gu >= cm * 10000).sum()
            r[f"ge_{cm}cm"] = lo
        gap.append(r)
    dump("gaps", gap)
    cases = read(base / "cases.csv")
    assert len(cases) == 2
    assert (cases.triple_hi <= cases.threshold_cm * 100).all() and (
        cases.all_lo > cases.threshold_cm * 100
    ).all()
    cases = cases.astype(
        {k: float for k in ["all_lo", "all_hi", "triple_lo", "triple_hi"]}
    )
    for v in cases.itertuples():
        if v.exempt == 0:
            a = tdata[(tdata.site == v.site) & (tdata.n == v.n) & (tdata.gl >= 500000)]
            assert len(a) == 1
            for k in ["all_lo", "all_hi", "triple_lo", "triple_hi"]:
                cases.loc[v.Index, k] = int(a[k].iloc[0]) / 100
    for k in ["all_lo", "all_hi", "triple_lo", "triple_hi"]:
        cases[k] = cases[k] / 10000.0
    dump("local", cases)
    sc = []
    allprof = []
    compact = []
    lookup = {}
    budget = []
    data = {}
    for v, a in SETTINGS:
        c = read(base / f"continuous_{v}_{a}.csv")
        assert (
            c.path.is_unique and set(c.path) == set(tdata.path) and c.n.sum() == 58946
        )
        for t in radii(v, a):
            z = read(base / f"curves_{v}_{a}_{t}.csv")
            assert z.path.is_unique and set(z.path) == set(c[c["first"] > t].path)
            assert z.mixed.eq(1).all()
            assert z.t.eq(t).all() and z.v.eq(v).all() and z.a.eq(a).all()
            data[v, a, t] = z
            cfg = dict(v=v, a=a, cm=t)
            for group, d in groups(c):
                u = z[z.path.isin(d.path)]
                x = compose(u.profile)
                j = compose(u.weak)
                assert len(x) == u.cuts.sum() + 1 and len(j) == u.scalar.sum() + 1
                out = dict(
                    **cfg,
                    group=group,
                    paths=len(d),
                    paired=d.n.sum(),
                    E_lower=d.lo.max(),
                    E_upper=d.hi.max(),
                    active=len(u),
                    pair=u.pair.sum(),
                    scalar=u.scalar.sum(),
                    C=len(x) - 1,
                    F_weak=j[0],
                    F0=x[0],
                    F5=x[min(len(x) - 1, 5)],
                    F10=x[min(len(x) - 1, 10)],
                    F20=x[min(len(x) - 1, 20)],
                    extra=u.added.sum(),
                    refined=(u.added > 0).sum(),
                    tasks=u.cuts.sum() + len(u),
                )
                sc.append(out)
                if group == "all":
                    lookup[v, a, t] = x
                    for k, (s, tt) in enumerate(zip(x, j + [0] * (len(x) - len(j)))):
                        allprof.append(dict(**cfg, k=k, lower_3=tt, exact=s))
                    for key, r in Counter(zip(z.profile, z.weak)).items():
                        compact.append(
                            dict(**cfg, profile=key[0], weak=key[1], count=r)
                        )
    dump("sensitivity", sc)
    dump("frontier", allprof)
    dump("histograms", compact)
    s = read(base / "shifts.csv")
    cert = []
    for (t, delta), g in s.groupby(["t", "delta"]):
        lo = lookup[30, 8, t + delta]
        nominal = lookup[30, 8, t]
        hi = lookup[30, 8, t - delta]
        z = data[30, 8, t - delta]
        winner = g[g.same == 1].drop_duplicates("path")
        assert (
            len(g) == len(z) * 4
            and len(winner) == len(z)
            and set(z.path) == set(winner.path)
        )
        assert compose(winner.profile) == hi
        for mode, num in winner.groupby("mode").size().items():
            cert.append(dict(cm=t, delta_cm=delta, rule=mode, paths=num))
        for k, f in enumerate(hi):
            b = lo[min(k, len(lo) - 1)]
            c = nominal[min(k, len(nominal) - 1)]
            assert b <= c <= f
            budget.append(dict(cm=t, delta_cm=delta, k=k, best=b, nominal=c, worst=f))
    dump("robust", budget)
    dump("shift_rules", cert)
    df = pd.DataFrame(sc)
    print(
        df[df.group == "all"][["v", "a", "cm", "C", "F0", "F20", "extra"]].to_string(
            index=False
        )
    )
    print(pd.DataFrame(gap).to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
