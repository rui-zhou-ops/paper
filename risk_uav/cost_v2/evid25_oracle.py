"""25N. Post hoc relaxation only. The oracle may see strict answers, never informs fit."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import check, profile, write_new
from evid25_core import envelope
from joint25 import components
from nest25_core import cap, optimum, pack
from select25_fit import data
from select25_freeze import KEY, read_scores, roster
from select25_joint import exact


def convolution(blocks):
    f = [0]
    for t in blocks:
        h = [sum(map(len, blocks)) + 1] * (len(f) + len(t) - 1)
        for n, x in enumerate(f):
            for k, y in enumerate(t):
                h[n + k] = min(h[n + k], x + y)
        f = h
    return f


def oracle(r, v, s, z):
    rows = defaultdict(list)
    for node, b in r.groupby("node"):
        curves = []
        for x in b.itertuples():
            ids = s.index[s.seq.eq(x.seq)]
            by = {(i.old, i.new): i.Index for i in s.loc[ids].itertuples()}
            utility = {}
            box = {}
            for e, i in by.items():
                scores = [
                    s.at[i, "U_direct"],
                    s.at[i, "UE_direct"],
                    z.at[i, "plain_rank"],
                    z.at[i, "relative_rank"],
                ]
                low = min(
                    *scores,
                    *(
                        s.at[i, a + "_" + h]
                        for a in ("U", "UE")
                        for h in ("known", "same")
                    ),
                )
                utility[e] = max(scores)
                box[e] = (low, low, max(scores))
            _, optimistic, _, curve = envelope(box)
            raw = pack(utility)["frozen"]
            path, _ = optimum(raw)
            count = cap(curve)
            check(len(path) == count, "Menu endpoint")
            # Reference accessed only after the label-free max-score path is fixed.
            flags = {e: int(not v.at[by[e], "strict_ok"]) for e in optimistic}
            max_edges = max(
                (n.bit_count() for n, _ in components(sorted(optimistic))), default=0
            )
            check(max_edges <= 18, "Component limit")
            best = exact(optimistic, flags, count)
            free = profile(flags)
            curves.append(best)
            for k, value in enumerate(best):
                check(free[k] <= value <= k, "Oracle lower bound")
                rows["oracle"].append(
                    {
                        "node": node,
                        "seq": x.seq,
                        "k": k,
                        "free": free[k],
                        "floor": value,
                    }
                )
            ix = [by[e] for e in path]
            rows["extreme"].append(
                {
                    "node": node,
                    "seq": x.seq,
                    "maximum": count,
                    "component": max_edges,
                    "failed": sum(flags[e] for e in path),
                    "skip": int(v.loc[ix, "skipped"].sum()),
                    "unknown": int(v.loc[ix, "audit"].eq("unknown").sum()),
                }
            )
        total = convolution(curves)
        target = int(b.fixed.sum()) + 1
        for k, f in enumerate(total):
            rows["batch"].append(
                {
                    "node": node,
                    "k": k,
                    "minimum_failed": f,
                    "target": target,
                    "allowed": k // 10,
                    "attainable_in_relaxation": int(k >= target and 10 * f <= k),
                }
            )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    run = a.run
    s = read_scores(run / "fit/scores.csv")
    z = read_scores(run / "fit/latent.csv")
    d = read_scores(run / "sealed/decisions.csv")
    v = data(a.k)
    check(all(t[KEY].equals(s[KEY]) for t in (z, d, v)), "Keys")
    write_new(run / "report/posthoc", oracle(roster(), v, s, z))
