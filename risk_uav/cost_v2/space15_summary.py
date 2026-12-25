"""Anonymous paired benchmark summaries. No scope contains held-out intersections."""

from space15_data import np, pd, Path, sys, read, save, hashed, LOCK, PUB, DEV

KEY = ["path", "threshold", "k"]


def dump(name, items):
    d = pd.DataFrame(items)
    assert not {"path", "stamp", "seq", "frame", "obj"} & set(d)
    save(PUB / (name + ".csv"), d)
    print(name, d.to_string(index=False), sep="\n")


def groups(x):
    yield "all", x
    for T, a in x.groupby("threshold"):
        yield "T" + str(T), a


def match(x, truth):
    assert set(x.site) <= set(DEV)
    q = x.merge(truth, how="left", on=KEY, validate="many_to_one")
    assert len(q) == len(x) and q.goal.notna().all()
    return q


def continuous(out):
    a = read(out / "conic.csv")
    assert len(a) == 1141 * 2 * 3 and set(a.site) == set(DEV)
    assert (
        not a.duplicated(["path", "method", "rep"]).any() and not a.isna().any().any()
    )
    d = []
    for method, g in a.groupby("method"):
        for name, w in [("all", g)] + list(g.groupby("site")):
            q = w.groupby("path").agg(
                {
                    "n": "first",
                    "gap": "max",
                    "sep": "max",
                    "lo": "min",
                    "hi": "max",
                    "wall": "median",
                }
            )
            z = w.groupby("rep").wall.sum()
            d.append(
                dict(
                    method=method,
                    site=name,
                    paths=len(q),
                    positions=q.n.sum(),
                    seconds=z.median(),
                    fastest=z.min(),
                    slowest=z.max(),
                    median_ms=1000 * q.wall.median(),
                    p95_ms=1000 * q.wall.quantile(0.95),
                    within_mm=(q.gap <= 0.001).sum(),
                    median_gap=q.gap.median(),
                    worst_gap=q.gap.max(),
                    max_lo=q.lo.max(),
                    max_hi=q.hi.max(),
                    disjoint=(q.sep > 1e-6).sum(),
                )
            )
    dump("continuous", d)
    dump("status", a.groupby(["method", "status"]).size().rename("runs").reset_index())


def direct(out, truth):
    d = []
    for file in ("scip", "unit", "extend"):
        a = match(read(out / (file + ".csv")), truth)
        assert not a.duplicated(KEY + ["strong"]).any()
        if file != "extend":
            assert len(a) == 242
        for s, u in a.groupby("strong"):
            for name, w in groups(u):
                ok = w.status == "optimal"
                right = w.obj == w.goal
                rec = (w.raw == w.goal) | (w.reconstructed == w.goal)
                valid = right & ok & rec
                gap = np.maximum(0, w.obj - np.ceil(w.dual - 1e-6))
                d.append(
                    dict(
                        model=file,
                        strong=s,
                        group=name,
                        n=len(w),
                        optimal=ok.sum(),
                        timeout=(w.status == "timelimit").sum(),
                        incumbent=w.obj.notna().sum(),
                        correct_objective=right.sum(),
                        wrong_opt=(ok & ~right).sum(),
                        bad_dual=(w.dual > w.goal + 1e-6).sum(),
                        raw_exact=(w.raw == w.goal).sum(),
                        rebuilt_exact=(w.reconstructed == w.goal).sum(),
                        either_exact=rec.sum(),
                        verified_opt=valid.sum(),
                        wall=w.wall.sum(),
                        build=w.build.sum(),
                        solve=w.solve.sum(),
                        rebuild=w.polish.sum(),
                        median_ms=w.wall.median() * 1e3,
                        gap_positive=(gap > 0).sum(),
                        gap_max=gap.max(),
                    )
                )
    dump("direct", d)
    mid = truth.groupby(KEY[:2]).k.transform("max") // 2
    pick = truth[truth.k == mid]
    rows = []
    for file in ("scip", "unit"):
        u = read(out / (file + ".csv")).merge(pick, on=KEY)
        for s, w in u.groupby("strong"):
            assert len(w) == 33
            ok = (
                (w.status == "optimal")
                & (w.obj == w.goal)
                & ((w.raw == w.goal) | (w.reconstructed == w.goal))
            )
            rows.append(
                dict(
                    model=file,
                    strong=s,
                    verified=ok.sum(),
                    time=w.wall.sum(),
                    rebuild=w.polish.sum(),
                )
            )
    dump("middle", rows)


def tables(u, auto):
    rows = []
    key = ["path", "threshold", "rep", "method"] + ([] if auto else ["scope"])
    grouped = (
        u.groupby(key)
        .agg(
            {
                "site": "first",
                "n": "first",
                "k": "size",
                "edge": "first",
                "core": "first",
                "verify": "sum",
                "tests": "first",
                "states": "first",
                "transitions": "first",
                **({"gaps": "first"} if auto else {"ne": "first", "rational": "first"}),
            }
        )
        .reset_index()
    )
    grouped["wall"] = (
        grouped.edge + grouped.core + grouped.verify + (0 if auto else grouped.rational)
    )
    for (scope, method), d in (
        grouped.groupby(["scope", "method"])
        if not auto
        else [(("all", m), q) for m, q in grouped.groupby("method")]
    ):
        q0 = u[u.method == method]
        if not auto:
            q0 = q0[q0.scope == scope]
        for tag, w in groups(d):
            q = q0 if tag == "all" else q0[q0.threshold == int(tag[1:])]
            counts = (
                q.assign(verified=(q.upper == q.goal), exact=(q.lower == q.goal))
                .groupby("rep")
                .agg({"verified": "sum", "exact": "sum"})
            )
            x = w.groupby("rep").sum(numeric_only=True, min_count=1)
            assert len(x) == 5
            rows.append(
                dict(
                    scope=scope,
                    method=method,
                    group=tag,
                    workloads=len(w) // 5,
                    budgets=int(x.k.median()),
                    lower_match=counts.exact.min(),
                    constructed=counts.verified.min(),
                    endpoints=x.gaps.median() if auto else None,
                    tests=x.tests.median(),
                    transitions=x.transitions.median(),
                    states=x.states.median(),
                    generation=x.edge.median(),
                    rational=None if auto else x.rational.median(),
                    core=x.core.median(),
                    verify=x.verify.median(),
                    total=x.wall.median(),
                    fastest=x.wall.min(),
                    slowest=x.wall.max(),
                )
            )
    dump("auto" if auto else "combo", rows)
    return grouped


def combo(out, truth):
    u = match(read(out / "combo.csv"), truth)
    assert len(u) == 2310 and not u.duplicated(KEY + ["method", "scope", "rep"]).any()
    assert (u.lower == u.goal).all() and (u.upper == u.goal).all()
    g = tables(u, False)
    w = (
        g[g.scope == "all"]
        .groupby(["path", "threshold", "method"])
        .median(numeric_only=True)
        .reset_index()
    )
    strata = []
    for group, d in [
        ("all", w),
        ("short", w[w.n < 50]),
        ("long", w[w.n >= 50]),
        ("few", w[w["ne"] < 100]),
        ("many", w[w["ne"] >= 100]),
        ("without_max_edges", w[w["ne"] < w["ne"].max()]),
    ]:
        for method, a in d.groupby("method"):
            v = d[d.method == "prefix"].set_index(KEY[:2])
            b = a.set_index(KEY[:2])
            strata.append(
                dict(
                    group=group,
                    method=method,
                    tasks=len(b),
                    edges=b["ne"].sum(),
                    sum_core=b.core.sum(),
                    sum_total=b.wall.sum(),
                    prefix_faster_core=(v.core < b.core).sum(),
                    prefix_faster_total=(v.wall < b.wall).sum(),
                )
            )
    dump("strata", strata)
    r = read(out / "memory.csv")
    dump(
        "memory",
        r.groupby("method").python_bytes.agg(["size", "median", "max"]).reset_index(),
    )


def auto(out, truth):
    a = match(read(out / "auto.csv"), truth)
    assert not a.duplicated(KEY + ["rep", "method"]).any()
    assert len(a) == 121 * 4 * 5
    assert (a.upper == a.goal).all() and (a.lower == a.goal).all()
    g = tables(a, True)
    s = read(out / "screen.csv")
    assert len(s) == 1141 * 5 and set(s.site) == set(DEV)
    q0 = s.groupby("rep").sum(numeric_only=True)
    rows = []
    for method, w in g.groupby("method"):
        timing = w.groupby("rep").wall.sum() + q0.screen
        rows.append(
            dict(
                method=method,
                paired=int(q0.n.min()),
                active=int(q0.active.min()),
                screen=q0.screen.median(),
                wall=timing.median(),
                fastest=timing.min(),
                slowest=timing.max(),
            )
        )
    dump("screen", rows)
    times = []
    for (method, rep), v in g.groupby(["method", "rep"]):
        times.append(
            dict(
                method=method,
                rep=rep,
                screen=q0.loc[rep, "screen"],
                edge=v.edge.sum(),
                core=v.core.sum(),
                verify=v.verify.sum(),
                wall=v.wall.sum() + q0.loc[rep, "screen"],
            )
        )
    dump("paired", times)
    per = []
    for site, y in s.groupby("site"):
        sc = y.groupby("rep").screen.sum()
        for method, w in g.groupby("method"):
            x = (
                w[w.site == site]
                .groupby("rep")
                .sum(numeric_only=True)
                .reindex(sc.index, fill_value=0)
            )
            per.append(
                dict(
                    site=site,
                    method=method,
                    paths=len(y) // 5,
                    n=y.n.sum() // 5,
                    active=y.active.sum() // 5,
                    budgets=int(x.k.min()),
                    core=x.core.median(),
                    wall=(x.wall + sc).median(),
                )
            )
    dump("sites", per)


def reuse(out, truth):
    u = match(read(out / "reuse.csv"), truth)
    assert len(u) == 363 and not u.duplicated(KEY + ["rep"]).any()
    rows = []
    for rep, w in u.groupby("rep"):
        ok = w.status == "optimal"
        right = w.obj == w.goal
        good = (w.raw == w.goal) | (w.reconstructed == w.goal)
        rows.append(
            dict(
                rep=rep,
                n=len(w),
                optimal=ok.sum(),
                timeout=(w.status == "timelimit").sum(),
                wrong_opt=(ok & ~right).sum(),
                verified_opt=(ok & right & good).sum(),
                raw_exact=(w.raw == w.goal).sum(),
                rebuilt_exact=(w.reconstructed == w.goal).sum(),
                carry=(w.stored > 0).sum(),
                build=w.build.sum(),
                solve=w.solve.sum(),
                rebuild=w.polish.sum(),
                elapsed=w.elapsed.sum(),
            )
        )
    dump("reuse", rows)


def run(root, items):
    global PUB
    import os

    if os.environ.get("SPACE15_EXPORT"):
        PUB = Path(os.environ["SPACE15_EXPORT"])
        PUB.mkdir(parents=True, exist_ok=True)
    out = root / "space15"
    assert hashed(root / "space14/full.csv") == LOCK["space14/full.csv"]
    truth = read(root / "space14/full.csv")[KEY + ["lower"]].rename(
        columns={"lower": "goal"}
    )
    for x in items:
        if x == "reuse":
            reuse(out, truth)
        elif x == "continuous":
            continuous(out)
        elif x == "direct":
            direct(out, truth)
        elif x == "combo":
            combo(out, truth)
        elif x == "auto":
            auto(out, truth)
        else:
            raise ValueError(x)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        sys.argv[2:] or ["continuous", "direct", "combo", "auto", "reuse"],
    )
