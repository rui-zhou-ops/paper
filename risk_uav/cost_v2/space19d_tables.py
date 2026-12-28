"""Post-lock public aggregates only. No individual data or timestamps."""

from space19d_eval import (
    loadrounds,
    read,
    sys,
    Path,
    np,
    pd,
    LEVELS,
    METHODS,
    guard,
    old,
    paths,
)
from space18_force import coords, US
from space19d_algo import sq
from statistics import median


def cases(root, dest):
    a = read(dest / "private_cases.csv").set_index("path")
    b = read(dest / "private_mechanisms.csv").set_index("path")
    assert set(b.index) == set(a[a.exact == 0].index) and len(b) == 183
    a = a.join(b, validate="1:1")
    # In the intermediate join, k=2 was a lower bound outside the hard group.
    # Exactly the three nontrivial pair equalities saturate the old k2 count.
    a.loc[(a.k == 2) & (a.route != "pair"), "k"] = 3
    for row in (
        read(Path(__file__).with_name("results") / "space17/sizes.csv")
        .head(5)
        .itertuples()
    ):
        d = a if row.group == "all" else a[a.site == row.group]
        assert len(d) == row.paths and all(
            (d.k == k).sum() == getattr(row, "k" + str(k)) for k in range(7)
        )
    assert (a[a.hard == 1].need == a[a.hard == 1].k).sum() == 105
    z = old(root)["support"]
    for p, s, m, y, h in paths(root):
        D, Y = coords(y)
        fast = any(
            sq((u - x, v - z0)) * US**2 > (30 * t * D) ** 2
            for (x, z0), (u, v), t in zip(Y, Y[1:], h)
        )
        assert fast == a.loc[p, "quick"]
    a["E3lo"] = z.lb3
    a["E3hi"] = np.where(z.opt3_lo > 0, np.minimum(a.hi, z.lo - z.opt3_lo), a.hi)
    assert (a.E3lo == z.hi - z.opt3_hi).all()
    assert (a.E3lo <= a.E3hi).all()
    return a


def groups(d):
    yield "all", d
    for s in ["08", "09", "10", "13"]:
        yield s, d[d.site == s]
    yield "long", d[d.long == 1]
    yield "hard", d[d.hard == 1]
    yield "rest", d[d.hard == 0]
    yield "near", d[(d.exact == 0) & (d.hard == 0)]
    yield "equal", d[d.exact == 1]
    yield "fixed", d[(d.hard == 1) & (d.need == d.k)]
    yield "pack", d[(d.hard == 1) & (d.need < d.k)]
    yield "hard4", d[d.k == 4]
    yield "hard56", d[d.k > 4]


def parts(d):
    yield from groups(d)
    for s in ["08", "09", "10", "13"]:
        yield "hard" + s, d[(d.site == s) & (d.hard == 1)]
    yield "short_span", d[(d.hard == 1) & (d.window <= 6)]
    yield "wide_span", d[(d.hard == 1) & (d.window > 6)]
    yield "hard_long", d[(d.long == 1) & (d.hard == 1)]
    base = d[(d.long == 1) & (d.hard == 0)]
    yield "other_long", base
    picks = []
    for r in d[(d.long == 1) & (d.hard == 1)].itertuples():
        subset = base[base.site == r.site]
        picks.append(
            min(subset.index, key=lambda i: (abs(int(subset.at[i, "n"]) - r.n), i))
        )
    yield "matched", base.loc[picks]


def statistics(d):
    profiles = []
    mech = []
    for g, x in parts(d):
        if g == "matched":
            dist = abs(x.n.to_numpy() - d[(d.long == 1) & (d.hard == 1)].n.to_numpy())
        profiles.append(
            dict(
                group=g,
                count=len(x),
                distinct=x.index.nunique(),
                positions=x.n.sum(),
                median_n=x.n.median(),
                median_sec=x.time.median() / 1e6,
                median_max_dt_us=x.hmax.median(),
                gap_ge150ms=x.skip.sum(),
                raw_fast=x.quick.sum(),
                mixed=x.mixed.sum(),
                E_gt10m=(x.lo > 10**7).sum(),
                E_gt10m_possible=(x.hi > 10**7).sum(),
                median_L=x.lo.median(),
                median_U=x.hi.median(),
                median_gap3lo=x.gap3lo.median(),
                median_gap3hi=x.gap3hi.median(),
                max_gap3lo=x.gap3lo.max(),
                max_gap3hi=x.gap3hi.max(),
                min_gap3lo=x.gap3lo.min(),
                min_gap3hi=x.gap3hi.min(),
                equal=x.exact.sum(),
                inside=(x.route == "inside").sum(),
                outside=(x.route == "outside").sum(),
                k_sum=x.k.sum(),
                need_k=((x.need == x.k) & (x.hard == 1)).sum(),
                D4_fallback=(x.D4why == "fallback").sum(),
                match_exact=(dist == 0).sum() if g == "matched" else "",
                match_max=dist.max() if g == "matched" else "",
            )
        )
        if not (x.exact == 0).all():
            continue
        assert (x.window >= x.k).all() and (x.window <= x.n).all()
        z = dict(
            group=g,
            count=len(x),
            queries=x.checks.sum(),
            fine=x.fine.sum(),
            median_W=x.window.median(),
            max_W=x.window.max(),
            W_eq_k=(x.window == x.k).sum(),
            W_eq_outer=(x.window == x.outer).sum(),
            W_le6=(x.window <= 6).sum(),
            W_ge_half=(2 * x.window >= x.n).sum(),
            median_fraction=(x.window / x.n).median(),
            W_eq_n=(x.window == x.n).sum(),
            W_gt10=(x.window > 10).sum(),
        )
        for mode in ["speed", "turn"]:
            for name in ["alone", "loss"]:
                col = x[mode + "_" + name]
                z[mode + "_" + name] = (col == 1).sum()
                z[mode + "_" + name + "_unknown"] = (col == -1).sum()
            l = x[mode + "_lo"]
            u = x[mode + "_hi"]
            z[mode + "_width_max"] = (u - l).max()
            z[mode + "_min_over3_L"] = (l - x.E3hi).min()
            z[mode + "_max_over3_U"] = (u - x.E3lo).max()
            z[mode + "_drop_min_L"] = max(0, (x.lo - u).min())
            z[mode + "_drop_max_U"] = (x.hi - l).max()
        mech.append(z)
    return dict(profile=profiles, mechanism=mech)


def time_stats(ts, control):
    total = ts.sum(axis=1)
    med = np.median(ts, axis=0)
    v = {f"s{i+1}": total[i] / 1e9 for i in range(3)}
    v.update(
        median_s=np.median(total) / 1e9,
        path_median_ms=median(med) / 1e6,
        path_p90_ms=np.quantile(med, 0.9) / 1e6,
        path_p99_ms=np.quantile(med, 0.99) / 1e6,
    )
    if control is not None:
        v.update(
            wins=(med < np.median(control, axis=0)).sum(),
            ties=(med == np.median(control, axis=0)).sum(),
            rounds_faster=(total < control.sum(axis=1)).sum(),
        )
    return v


def accuracy(d, runs):
    rows = []
    for group, x in groups(d):
        for m in METHODS[1:] + ("D6",):
            a = x[m + "gaplo"]
            b = x[m + "gaphi"]
            assert ((0 <= a) & (a <= b)).all()
            rec = dict(
                group=group,
                method=m,
                count=len(x),
                cap_sum=x[m + "cap"].sum(),
                max_L=a.max(),
                max_U=b.max(),
                median_L=a.median(),
                median_U=b.median(),
            )
            for t in sorted(LEVELS):
                rec["pass" + str(t)] = (b < t).sum()
                rec["fail" + str(t)] = (a >= t).sum()
                rec["unknown" + str(t)] = ((a < t) & (b >= t)).sum()
            if m in ("D1", "D2", "D3", "D4"):

                def elapsed(o):
                    return o["first4"][3] if o["first4"] else o["events"]["1000"]["ns"]

                tt = np.array(
                    [[elapsed(run[p, m]) for p in x.index] for run in runs.values()]
                )
                rec.update(time_stats(tt, None))
            rows.append(rec)
    return rows


def tables(d, runs, series, methods):
    online = []
    timing = []
    sizes = []
    for g, x in groups(d):
        for t in sorted(LEVELS):

            def take(r, p, m):
                return runs[r][p, m]["events"][str(t)]

            control = None
            for m in methods:
                z = pd.DataFrame([take(0, p, m) for p in x.index], index=x.index)
                key = dict(series=series, group=g, tol_um=t, method=m, count=len(x))
                tms = np.array(
                    [[take(r, p, m)["ns"] for p in x.index] for r in range(3)]
                )
                if m == "D0":
                    control = tms
                timing.append(dict(**key, **time_stats(tms, control)))
                good = z.why != "unresolved"
                width = z.U - z.L
                assert (
                    (~good)
                    | (
                        (z.L >= 0)
                        & (width >= 0)
                        & (width < t)
                        & (z.L <= x.hi)
                        & (z.U >= x.lo)
                    )
                ).all()
                assert (z["size"] <= z.used).all() and (z.used <= x.n).all()
                if m == "D7":
                    assert (z.U == [take(0, p, "D0")["U"] for p in x.index]).all()
                    assert all(
                        len(set(v)) == k for v, k in zip(z.S, z["size"]) if len(v)
                    )
                pre = good & (~z.why.isin(["fallback", "reuse"]))
                size = z["size"]
                v = dict(
                    **key,
                    certified=good.sum(),
                    pre=pre.sum(),
                    fallback=(z.why == "fallback").sum(),
                    reuse=(z.why == "reuse").sum(),
                    analytic=(z.why == "analytic").sum(),
                    pre_le4=(pre & (z.used <= 4)).sum(),
                    pre_sum=z.used[pre].sum(),
                    active_sum=z.used.sum(),
                    size_sum=size.sum(),
                    shorter=(good & (size < x.n)).sum(),
                    positive_shorter=(good & (size < x.n) & (size > 0)).sum(),
                    le4=(good & (size <= 4)).sum(),
                    size_mean=size.mean(),
                    size_median=size.median(),
                    size_p90=size.quantile(0.9),
                    size_max=size.max(),
                    width_median=width[good].median(),
                    width_p95=width[good].quantile(0.95),
                    width_max=width[good].max(),
                    **{
                        name: int(z[name].sum())
                        for name in ("bad", "full", "sub", "ext", "attempt")
                    },
                )
                if t == 1000:
                    assert ((~good) | (size >= x.k)).all()
                    v.update(
                        minimal=(good & (size == x.k)).sum(),
                        extra1=(good & (size == x.k + 1)).sum(),
                    )
                    sizes.append(
                        dict(
                            **key,
                            **{
                                "size" + str(i): int((size == i).sum())
                                for i in range(8)
                            },
                            larger=(size > 7).sum(),
                        )
                    )
                online.append(v)
    return online, timing, sizes


def main(root, dest, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(dest)
    _, runs = loadrounds(dest)
    _, extra = loadrounds(dest, "extra")
    d = cases(root, dest)
    results = statistics(d)
    results["accuracy"] = accuracy(d, runs)
    for name, a, b in zip(
        ["online", "timing", "sizes"],
        tables(d, runs, "main", METHODS),
        tables(d, extra, "extra", ("D0", "D7")),
    ):
        results[name] = a + b
    out.mkdir(exist_ok=True, parents=True)
    for name, records in results.items():
        z = pd.DataFrame(records)
        assert not set(z) & {
            "path",
            "seq",
            "frame",
            "stamp",
            "tid",
            "obj",
            "S",
            "y",
            "h",
        }
        z.to_csv(
            out / (name + ".csv"),
            float_format="%.12g",
            index=False,
            lineterminator="\n",
        )
        print(name, len(z))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
