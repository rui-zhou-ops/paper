"""25M. Outcome join after the final selections. All tables are aggregate."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from capacity import LIMIT, RESULTS, check
from nest25_core import ARMS, EVENTS, MAIN, STEPS, pack
from nest25_fit import tasks
from scene25_eval import save
from select25_eval import groups, metrics
from select25_fit import data
from select25_freeze import KEY, read_scores, roster
from select25_opt import price, witnesses


def stats(v, s, a):
    p = s.loc[v.index, a + "_direct"]
    y = s.loc[v.index, a + "_same"]
    q = s.loc[v.index, a + "_known"]
    c = v.audit.ne("unknown")
    return dict(
        **metrics(v, p),
        inverted=int(((p > y) | (y > q)).sum()),
        above_known=int((p > q).sum()),
        forecast_unknown=(1 - q).sum(),
        forecast_strict=(1 - y).sum(),
        known_se=((q - c.astype(float)) ** 2).sum(),
        same_se=((y - v.strict_ok.astype(float)) ** 2).sum(),
        direct_se=((p - v.direct.astype(float)) ** 2).sum(),
    )


def rate(v, s, a):
    x = stats(v, s, a)
    n = x["auto"]
    return dict(
        **x, mean_three_se=sum(x[e + "_se"] for e in EVENTS) / (3 * n) if n else np.nan
    )


def aggregate(v, s, u, r, vol, rows):
    for a in ARMS:
        volumes = vol[vol.method.eq(a)].set_index("seq")
        for x in r.itertuples():
            d = v[v.seq.eq(x.seq)]
            z = d[u.loc[d.index, a]]
            w = volumes.loc[x.seq]
            n = len(z)
            g = pack(
                {(i.old, i.new): s.at[i.Index, a + "_direct"] for i in d.itertuples()}
            )
            check(
                n == w.auto == z.new.nunique() == z.old.nunique()
                and all(len(edges) == w[k] for k, edges in g.items())
                and set(zip(z.old, z.new, strict=True)) <= set(g["frozen"]),
                "Sealed path",
            )
            check(
                sum(map(price, s.loc[z.index, a + "_direct"])) <= LIMIT * n,
                "Loss limit",
            )
            if a[0] != "A":
                check(
                    sum(map(price, s.loc[z.index, a + "_known"]))
                    <= sum(map(price, s.loc[z.index, a + "_same"]))
                    <= LIMIT * n,
                    "Redundant budgets",
                )
            rows["video"].append(
                dict(
                    method=a,
                    node=x.node,
                    seq=x.seq,
                    events=x.events,
                    fixed=x.fixed,
                    manual=x.events - n,
                    eligible=w.eligible,
                    screen=w.screen,
                    frozen=w.frozen,
                    **stats(z, s, a),
                )
            )
        for node, b in groups(r):
            d = v[v.seq.isin(b.seq)]
            chosen = d[u.loc[d.index, a]]
            z = rate(chosen, s, a)
            n = len(chosen)
            fixed = int(b.fixed.sum())
            by = chosen.groupby("seq").size()
            rows["summary"].append(
                dict(
                    method=a,
                    node=node,
                    events=b.events.sum(),
                    fixed=fixed,
                    manual=b.events.sum() - n,
                    active=len(by),
                    largest=max(by, default=0),
                    passes=bool(n > fixed and 10 * z["failed"] <= n),
                    **z,
                )
            )


def diagnostics(v, s, u, rows):
    y = tasks(v)
    for node, d in groups(v):
        for a in ARMS:
            p = s.loc[d.index, a + "_direct"]
            sets = {
                "all": d,
                "high": d[p >= 0.9],
                "selected": d[u.loc[d.index, a]],
                "anchor": d[u.loc[d.index, "AST"]],
            }
            for label, g in sets.items():
                rows["diagnostics"].append(
                    dict(node=node, method=a, subset=label, **rate(g, s, a))
                )
                if a.startswith("C"):
                    for h in STEPS:
                        ix = g.index.intersection(y[h].index)
                        actual = y[h].loc[ix].astype(float)
                        pred = s.loc[ix, a + "_" + h]
                        all_pred = s.loc[g.index, a + "_" + h]
                        rows["conditional"].append(
                            {
                                "node": node,
                                "method": a,
                                "subset": label,
                                "head": h,
                                "group": len(g),
                                "mean_all": all_pred.mean(),
                                "max_all": all_pred.max(),
                                "above90": (all_pred >= 0.9).sum(),
                                "n": len(ix),
                                "positive": int(actual.sum()),
                                "forecast": pred.sum(),
                                "error2": ((pred - actual) ** 2).sum(),
                            }
                        )
            if a.startswith("A"):
                b = "P" + a[1:]
                raw = s.loc[d.index, [a + "_" + e for e in EVENTS]].to_numpy()
                proj = s.loc[d.index, [b + "_" + e for e in EVENTS]].to_numpy()
                true = np.column_stack(
                    (d.audit.ne("unknown"), d.strict_ok, d.direct)
                ).astype(float)
                diff = (raw - true) ** 2 - (proj - true) ** 2
                move = ((raw - proj) ** 2).sum(axis=1)
                check(
                    np.all(diff.sum(axis=1) >= move - 1e-13)
                    and np.all(proj[:, 2] <= raw[:, 2] + 1e-15),
                    "Projection",
                )
                rows["projection"].append(
                    {
                        "node": node,
                        "method": a,
                        "n": len(d),
                        "changed": (move > 0).sum(),
                        "gain3": diff.sum(),
                        "move": move.sum(),
                        "better_direct": (diff[:, 2] > 0).sum(),
                        "worse_direct": (diff[:, 2] < 0).sum(),
                        "gain_direct": diff[:, 2].sum(),
                    }
                )
        for a, b in [
            ("AST", "PST"),
            ("AST", "CST"),
            ("CS", "CST"),
            ("C", "CS"),
            ("CT", "CST"),
        ]:
            old, new = u.loc[d.index, a], u.loc[d.index, b]
            for name, ix in (
                ("lost", old & ~new),
                ("kept", old & new),
                ("added", ~old & new),
            ):
                z = d[ix]
                rows["changes"].append(
                    dict(
                        node=node,
                        before=a,
                        after=b,
                        part=name,
                        old_direct=s.loc[z.index, a + "_direct"].sum(),
                        **metrics(z, s.loc[z.index, b + "_direct"]),
                    )
                )


def equal(v, s, r, rows):
    old = pd.read_csv(
        RESULTS / "netcost/analysis/by_video.csv", usecols=["method", "seq", "auto"]
    )
    r = r.assign(orig=r.seq.map(old[old.method.eq("count")].set_index("seq").auto))
    check(r.orig.sum() == 86, "Historical quota")
    for a in ARMS:
        pick = defaultdict(list)
        for x in r.itertuples():
            by = {(i.old, i.new): i.Index for i in v[v.seq.eq(x.seq)].itertuples()}
            w = {e: price(s.at[ix, a + "_direct"]) for e, ix in by.items()}
            plans = witnesses(w, max(int(x.fixed), int(x.orig)))
            for name in ("orig", "fixed"):
                pick[name].extend(by[e] for e in plans[int(getattr(x, name))])
        for name, ix in pick.items():
            for node, b in groups(r):
                z = v[v.index.isin(ix) & v.seq.isin(b.seq)]
                check(len(z) == b[name].sum(), "Size mismatch")
                rows["equal"].append(
                    dict(node=node, quota=name, method=a, **rate(z, s, a))
                )


def transfer(v, s, u, inside, rows):
    for held, g in inside.groupby("held"):
        lookup = pd.MultiIndex.from_frame(v[KEY])
        j = lookup.get_indexer(pd.MultiIndex.from_frame(g[KEY]))
        check(
            min(j) >= 0
            and len(set(j)) == len(j)
            and set(j) == set(v.index[v.node.ne(held)]),
            "Inner alignment",
        )
        g = g.set_axis(j)
        train = v.loc[g.index[g.selected]]
        test = v[v.node.eq(held) & u[MAIN]]
        for stage, z, p in [
            ("inner", train, g.p),
            ("outer", test, s[MAIN + "_direct"]),
        ]:
            rows["transfer"].append(
                dict(node=held, stage=stage, **metrics(z, p.loc[z.index]))
            )


def evaluate(k, run):
    s = read_scores(run / "fit/scores.csv")
    u = read_scores(run / "sealed/decisions.csv")
    vol = read_scores(run / "sealed/volumes.csv")
    inside = read_scores(run / "sealed/inner.csv")
    r = roster()
    v = data(k)
    check(s[KEY].equals(v[KEY]) and u[KEY].equals(v[KEY]), "Sealed keys")
    rows = defaultdict(list)
    aggregate(v, s, u, r, vol, rows)
    diagnostics(v, s, u, rows)
    equal(v, s, r, rows)
    transfer(v, s, u, inside, rows)
    save(rows, run / "report")
    for part in ("fit/calibration", "sealed/curves"):
        p = run / (part + ".csv")
        read_scores(p)
        (run / "report" / p.name).write_bytes(p.read_bytes())


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ("k", "run"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    evaluate(a.k, a.run)
