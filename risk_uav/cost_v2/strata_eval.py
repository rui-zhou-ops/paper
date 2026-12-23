"""Node 14: reference scoring only after the exact decisions have been sealed."""

import argparse
from pathlib import Path
from itertools import product

from strata import (
    np,
    pd,
    PAIR,
    EVENT,
    GROUP,
    AUTO14,
    SCENARIOS,
    METHODS,
    ROLES,
    VIDEOS,
    manual,
    require,
    locked,
)
from separation_eval import held_reference


def annotate(tables, labels):
    p = tables["pool"]
    a = tables["automatic"]
    m = manual(p, a).merge(labels[PAIR + ["audit"]], on=PAIR, validate="one_to_one")
    require(len(m) + a.method.eq("protected").sum() == len(p), "Manual pair lost")
    winners = p[p.role != "C"].merge(
        labels[PAIR + ["audit"]], on=PAIR, validate="one_to_one"
    )
    winners = winners[["seq", "old", "new", "audit"]].rename(
        columns={"new": "winner", "audit": "winlabel"}
    )
    m = m.merge(
        winners, on=["seq", "old", "winner"], how="left", validate="many_to_one"
    )
    require(not m.winlabel.isna().any(), "Winner missing")
    m["switch"] = m.role.eq("C") & m.audit.eq("correct") & m.winlabel.ne("correct")
    m["hard_switch"] = m["switch"] & m.winlabel.isin(["returns", "wrong"])
    m["hit"] = (
        m["switch"]
        | (m.role.eq("L") & m.audit.isin(["wrong", "returns"]))
        | (m.role.eq("H") & m.audit.eq("unknown"))
    )
    return m


def auto_summary(tables, labels):
    a = tables["automatic"]
    r = tables["roster"]
    pp = tables["pool"][PAIR + ["guard"]]
    z = a.merge(labels[PAIR + ["audit"]], on=PAIR, validate="many_to_one", how="left")
    z = z.merge(pp, on=PAIR, how="left", validate="many_to_one")
    require(
        z.audit.notna().all()
        and not z.duplicated(["method"] + EVENT).any()
        and not z.duplicated(["method"] + GROUP).any(),
        "Bad decisions",
    )
    rows = []
    for method, v in product(AUTO14, r.itertuples()):
        d = z[(z.method == method) & (z.seq == v.seq)]
        if method == "protected" and len(d):
            require(
                d.guard.notna().all() and d.guard.mean() <= 0.100000001,
                "Risk constraint failed",
            )
        rows.append(
            dict(
                method=method,
                seq=v.seq,
                events=v.events,
                auto=len(d),
                manual=v.events - len(d),
                guard_sum=d.guard.sum() if method == "protected" else 0.0,
                **{
                    s: d.audit.eq(s).sum()
                    for s in ("wrong", "returns", "unknown", "correct")
                }
            )
        )
    by = pd.DataFrame(rows)
    totals = by.groupby("method", sort=False).sum(numeric_only=True).reset_index()
    for d in (by, totals):
        d["strict"] = 1 - d.correct / d.auto.replace(0, np.nan)
        d["wrong_known"] = d.wrong / (d.correct + d.wrong).replace(0, np.nan)
        d["mean_guard"] = d.guard_sum.where(d.method == "protected") / d.auto.replace(
            0, np.nan
        )
        d.drop(columns="guard_sum", inplace=True)
        require(
            (d.auto == d.correct + d.wrong + d.returns + d.unknown).all(),
            "Bad outcome count",
        )
    for base in ("fixed2", "score", "split"):
        totals["saved_vs_" + base] = (
            int(totals.loc[totals.method == base, "manual"].iloc[0]) - totals.manual
        )
    totals["both"] = (
        (totals.saved_vs_fixed2 > 0) & (totals.strict <= 0.10) & (totals.auto > 0)
    )
    return totals, by


def layers(m, roster, by):
    rows = []
    for r in roster.itertuples():
        v = m[m.seq.eq(r.seq)]
        auto = by[(by.seq == r.seq) & (by.method == "protected")].auto.sum()
        missing = r.events - auto - len(v)
        require(missing >= 0, "Impossible event count")
        for role in (*ROLES, "H_high_U", "H_low_U", "missing"):
            sub = v[v.role.eq(role)]
            if role.startswith("H_"):
                sub = v[v.role.eq("H") & ((v.evidence >= 0.5) == (role == "H_high_U"))]
            rows.append(
                dict(
                    seq=r.seq,
                    role=role,
                    n=missing if role == "missing" else len(sub),
                    **{
                        s: sub.audit.eq(s).sum()
                        for s in ("correct", "wrong", "returns", "unknown")
                    },
                    hard_switch=sub.hard_switch.sum(),
                    hits=sub.hit.sum(),
                    expected=sub.value.sum(),
                    schedulable=sub.schedulable.sum(),
                    available=(sub.schedulable & sub.hit).sum()
                )
            )
    x = pd.DataFrame(rows)
    totals = x.groupby("role", sort=False).sum(numeric_only=True).reset_index()
    for a in (x, totals):
        for col in ("expected", "hits"):
            a[col + "_rate"] = a[col] / a.n.where(a.role.ne("missing") & (a.n > 0))
    return totals, x


def priority(m, tables):
    data = tables["queues"]
    q = data.merge(
        m[PAIR + ["role", "hit", "value", "schedulable", "hard_switch"]],
        on=PAIR + ["role"],
        how="left",
        validate="many_to_one",
    )
    require(len(q) == len(data) and q.schedulable.eq(True).all(), "Non-eligible queue")
    require(not q.duplicated(["method", "scenario"] + EVENT).any(), "Repeated item")
    rows = []
    # Include sequences with no priority tasks in the denominator.
    for seq in tables["roster"].seq:
        sub = m[(m.seq == seq) & m.schedulable]
        pool = q[q.seq == seq]
        counts = sub.role.value_counts()
        for scenario, (weight, percent) in SCENARIOS.items():
            cap = int(np.where(sub.role.eq("L"), 1, weight).sum()) * percent // 100
            for method in METHODS:
                d = pool[(pool.method == method) & (pool.scenario == scenario)]
                require(
                    (d.cap == cap).all() and d.units.sum() <= cap, "Budget mismatch"
                )
                require(
                    (d.units == np.where(d.role == "L", 1, weight)).all(),
                    "Cost mismatch",
                )
                row = dict(
                    seq=seq,
                    method=method,
                    scenario=scenario,
                    cap=cap,
                    spent=d.units.sum(),
                    n=len(d),
                    hits=d.hit.sum(),
                    expected=d.value.sum(),
                    hard_switch=d.hard_switch.sum(),
                )
                for role in ROLES:
                    z = d[d.role == role]
                    require(
                        method == "free" or len(z) >= counts.get(role, 0) // 10,
                        "Floor not met",
                    )
                    row[role + "_n"] = len(z)
                    row[role + "_hit"] = z.hit.sum()
                rows.append(row)
    by = pd.DataFrame(rows)
    totals = (
        by.groupby(["scenario", "method"], sort=False)
        .sum(numeric_only=True)
        .reset_index()
    )
    return totals, by


def bootstrap(by):
    b = by[by.scenario == "primary"].pivot(index="seq", columns="method", values="hits")
    b = b.groupby(b.index.str[:3]).sum()
    rng = np.random.default_rng(1406)
    ix = rng.integers(len(b), size=(5000, len(b)))
    rows = []
    for base in b.columns.drop("strata"):
        delta = (b.strata - b[base]).to_numpy()
        draws = delta[ix].sum(axis=1)
        rows.append(
            dict(
                base=base,
                prefixes=len(b),
                difference=delta.sum(),
                positive=(delta > 0).sum(),
                tied=(delta == 0).sum(),
                negative=(delta < 0).sum(),
                p025=np.quantile(draws, 0.025),
                p975=np.quantile(draws, 0.975),
            )
        )
    return pd.DataFrame(rows)


def evaluate(tables, labels):
    m = annotate(tables, labels)
    a, b = auto_summary(tables, labels)
    c, d = layers(m, tables["roster"], b)
    e, f = priority(m, tables)
    require(
        c.loc[c.role.isin([*ROLES, "missing"]), "n"].sum()
        == a.loc[a.method == "protected", "manual"].sum(),
        "Manual count mismatch",
    )
    return dict(
        automatic=a,
        auto_by_video=b,
        layers=c,
        layers_by_video=d,
        priority=e,
        priority_by_video=f,
        bootstrap=bootstrap(f),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("locked", "tracks", "toolkit-zip", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    tables = locked(args.locked)
    labels = held_reference(tables["roster"], args.tracks, args.toolkit_zip, VIDEOS)
    results = evaluate(tables, labels)
    args.out.mkdir(parents=True, exist_ok=False)
    for k, t in results.items():
        t.to_csv(
            args.out / (k + ".csv"),
            index=False,
            mode="x",
            lineterminator="\n",
            float_format="%.10g",
        )
        if "by_video" not in k:
            if k == "priority":
                t = t[t.scenario == "primary"]
            print(t.to_string(index=False))
