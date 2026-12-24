"""25N. Join strict outcomes after sealing. Volume and same-quota rules follow M."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import pandas as pd

from capacity import LIMIT, RESULTS, check
from evid25_core import ARMS
from nest25_core import pack
from nest25_eval import rate, stats
from scene25_eval import save
from select25_eval import groups
from select25_fit import data
from select25_freeze import KEY, read_scores, roster
from select25_opt import price, witnesses
from select25_rank import pair_stats

M_DIGEST = (
    "7a93e144d33da9a08826579165a5fb83a4ecbb812824ae8f30d6b4f42829b2d3",
    "a2b2c07095bde94681f99cf4e0985a17e0214f7abf477cfb174272343bcae95a",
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
            if not a.startswith("U"):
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


def inputs(k, m, run):
    u = read_scores(run / "sealed/decisions.csv")
    s = read_scores(run / "fit/scores.csv")
    v = data(k)
    check(v[KEY].equals(u[KEY]) and v[KEY].equals(s[KEY]), "Key alignment")
    for f, digest in zip(("fit/scores", "sealed/decisions"), M_DIGEST, strict=True):
        path = m / (f + ".csv")
        check(sha256(path.read_bytes()).hexdigest() == digest, "M digest")
    a = read_scores(m / "fit/scores.csv")
    b = read_scores(m / "sealed/decisions.csv")
    check(a[KEY].equals(v[KEY]) and b[KEY].equals(v[KEY]), "M keys")
    anchors = {"M_high": a.A_direct >= 0.9, "M_P": b.P, "M_AST": b.AST}
    check([int(x.sum()) for x in anchors.values()] == [99, 112, 61], "M masks")
    return v, s, u, anchors


def report(v, s, u, anchors, rows):
    for node, d in groups(v):
        fixed = d[anchors["M_high"].loc[d.index]]
        full = [g for _, g in d.groupby("seq")]
        hard = [g for _, g in fixed.groupby("seq")]
        event = [
            g for _, g in d.groupby(["seq", "new"]) if g.direct.any() and len(g) > 1
        ]
        for a in ARMS:
            p = s.loc[d.index, a + "_direct"]
            baseline = "UE" if "E" in a else "U"
            masks = {
                "all": p >= 0,
                "raw_high": s.loc[d.index, baseline + "_direct"] >= 0.9,
                "high": p >= 0.9,
                "selected": u.loc[d.index, a],
                **{key: f.loc[d.index] for key, f in anchors.items()},
            }
            for key, mask in masks.items():
                z = d[mask]
                val = rate(z, s, a)
                rows["diagnostics"].append(
                    dict(
                        method=a,
                        node=node,
                        subset=key,
                        signed_direct=val["expected_direct"] - val["direct"],
                        signed_known=val["unknown"] - val["forecast_unknown"],
                        **val,
                    )
                )
            item = {"method": a, "node": node}
            for key, block in (("video", full), ("event", event), ("high", hard)):
                n, auc = pair_stats(block, p)
                item[key + "_pairs"] = n
                item[key + "_auc"] = auc
            rows["ranking"].append(item)
        for a, b in [
            ("U", "B"),
            ("UE", "E"),
            ("B", "E"),
            ("B", "W"),
            ("E", "EW"),
            ("R", "RW"),
            ("ER", "ERW"),
            ("E", "ER"),
            ("EW", "ERW"),
            ("B", "ERW"),
        ]:
            old, new = u.loc[d.index, a], u.loc[d.index, b]
            for label, ix in (
                ("original", old),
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
                        part=label,
                        original_expected=s.loc[z.index, a + "_direct"].sum(),
                        original_se=(
                            (s.loc[z.index, a + "_direct"] - z.direct.astype(float))
                            ** 2
                        ).sum(),
                        **stats(z, s, b),
                    )
                )


def evaluate(k, m, run):
    v, s, u, anchors = inputs(k, m, run)
    rows = defaultdict(list)
    r = roster()
    aggregate(v, s, u, r, read_scores(run / "sealed/volumes.csv"), rows)
    equal(v, s, r, rows)
    report(v, s, u, anchors, rows)
    save(rows, run / "report")
    for part in ("fit/rankers", "fit/weights", "sealed/curves"):
        path = run / (part + ".csv")
        read_scores(path)
        (run / "report" / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "m", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    evaluate(a.k, a.m, a.run)
