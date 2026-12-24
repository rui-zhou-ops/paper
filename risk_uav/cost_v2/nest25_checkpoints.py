"""25M. After sealing, check the target thresholds independently and isolate projection effects."""

from argparse import ArgumentParser
from collections import defaultdict
from math import ceil
from pathlib import Path

from capacity import check, profile, read, write_new
from nest25_bound import cap_scaled
from nest25_core import cap, pack
from select25_freeze import read_scores, roster
from select25_opt import price


def inspect(run):
    s = read_scores(run / "fit/scores.csv")
    vol = read_scores(run / "sealed/volumes.csv")
    rows = defaultdict(list)
    bounds = read(run / "bounds/bounds.csv")
    for x in roster().itertuples():
        v = s[s.seq.eq(x.seq)]
        by = {(i.old, i.new): i.Index for i in v.itertuples()}
        sizes = vol[vol.seq.eq(x.seq)].set_index("method").auto
        for mode in ("", "T", "S", "ST"):
            a, b = "A" + mode, "P" + mode
            before, after = (
                pack({e: s.at[i, m + "_direct"] for e, i in by.items()}) for m in (a, b)
            )
            old, new = before["frozen"], after["frozen"]
            same = {e: after["eligible"][e] for e in old}
            check(all(same[e] >= old[e] for e in old), "Pointwise order")
            limit = cap(profile(same))
            check(limit <= sizes[a], "Fixed graph projection")
            rows["graph"].append(
                {
                    "node": x.node,
                    "seq": x.seq,
                    "method": a,
                    "before": sizes[a],
                    "same_graph": limit,
                    "after": sizes[b],
                    "dropped": len(old.keys() - new.keys()),
                    "restored": len(new.keys() - old.keys()),
                }
            )
        graphs = pack({e: s.at[i, "CST_direct"] for e, i in by.items()})
        for row in bounds:
            if int(row["node"]) != x.node or not row["required"]:
                continue
            head = row["head"]
            other = ["CST_" + h for h in "qrd" if h != head]
            scale = 10000
            upper = ceil(float(row["required"]) * scale)
            a = graphs[row["graph"]]
            b = {e: price(s.at[by[e], other[0]] * s.at[by[e], other[1]]) for e in a}
            for t in {upper - 1, upper} if upper else (0,):
                weights = {e: (scale - t) * a[e] + t * b[e] for e in a}
                rows["brackets"].append(
                    {
                        "node": x.node,
                        "seq": x.seq,
                        "head": head,
                        "graph": row["graph"],
                        "basis_points": t,
                        "capacity": cap_scaled(profile(weights), scale),
                    }
                )
    rows["brackets"].sort(
        key=lambda z: (z["graph"], z["node"], z["seq"], z["head"], z["basis_points"])
    )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    write_new(run / "checks", inspect(run))
