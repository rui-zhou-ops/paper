"""25M. Label-free fixed-graph sensitivity, exact rational arithmetic inside."""

from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from capacity import check, profile, write_new
from nest25_core import MAIN, STEPS, pack, slot_thresholds, unlock
from select25_freeze import read_scores, roster
from select25_opt import price


def table(s, r):
    result = defaultdict(list)
    for node, batch in r.groupby("node"):
        groups = defaultdict(list)
        for seq in sorted(batch.seq):
            d = s[s.seq.eq(seq)]
            factors = {
                (x.old, x.new): (x.CST_q, x.CST_r, x.CST_d) for x in d.itertuples()
            }
            check(len(factors) == len(d) and MAIN == "CST", "Key")
            graphs = pack({e: q * r * t for e, (q, r, t) in factors.items()})
            for g in ("frozen", "eligible"):
                a = graphs[g]
                for j, head in enumerate(STEPS):
                    b = {
                        e: price(factors[e][(j + 1) % 3] * factors[e][(j + 2) % 3])
                        for e in a
                    }
                    ts = slot_thresholds(a, b)
                    groups[g, head].extend((seq, t) for t in ts)
                    points = {}
                    for step in range(5):
                        x = Fraction(step, 4)
                        weights = {e: (4 - step) * a[e] + step * b[e] for e in a}
                        # Validate all five marks via independent min-cost profiles.
                        count = cap_scaled(profile(weights), 4)
                        check(count == sum(t <= x for t in ts), "Profile disagreement")
                        points["n" + str(step * 25)] = count
                    result["ceilings"].append(
                        dict(node=node, seq=seq, graph=g, head=head, **points)
                    )
        target = int(batch.fixed.sum()) + 1
        for (g, head), pairs in groups.items():
            row = unlock(pairs, target)
            t = row.pop("required")
            result["bounds"].append(
                dict(
                    node=node,
                    graph=g,
                    head=head,
                    target=target,
                    **row,
                    required=float(Fraction(t)) if t else "",
                )
            )
        print("Completed", node, flush=True)
    return result


def cap_scaled(curve, scale):
    from capacity import LIMIT

    return max(k for k, c in enumerate(curve) if c <= k * LIMIT * scale)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    dec = read_scores(run / "sealed/decisions.csv")
    scores = read_scores(run / "fit/scores.csv")
    check(len(dec) == len(scores) == 5510, "Unsealed")
    write_new(run / "bounds", table(scores, roster()))
