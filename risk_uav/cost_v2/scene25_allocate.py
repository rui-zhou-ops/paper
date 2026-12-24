"""Exact cross-video minimax allocation. Only anonymous integer costs are required."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

from capacity import LIMIT, UNIT, check, read, write_new


def increments(curve):
    d = [v - u for u, v in pairwise(curve)]
    check(
        curve[0] == 0
        and d == sorted(d)
        and all(0 <= c <= UNIT for c in d)
        and curve[-1] <= LIMIT * len(d),
        "Ineligible prefix",
    )
    return d


def optima(curves, delta):
    """At each t minimize (cost + delta * largest allocation, cap, cost, quotas)."""
    check(0 <= delta <= UNIT // 2, "Stress range")
    units = sorted(
        (cost, s, k)
        for s, v in curves.items()
        for k, cost in enumerate(increments(v), 1)
    )
    solutions = {0: (0, 0, 0, ())}
    for h in range(1, max((k for _, _, k in units), default=0) + 1):
        bag = Counter()
        total = 0
        t = 0
        for cost, s, k in units:
            if k > h:
                continue
            bag[s] += 1
            check(bag[s] == k, "Non-prefix")
            total += cost
            t += 1
            val = (total + delta * h, h, total)
            if t not in solutions or val < solutions[t][:3]:
                solutions[t] = (*val, tuple(sorted(bag.items())))
    for t, (score, h, cost, q) in solutions.items():
        check(
            h == max((n for _, n in q), default=0)
            and cost == sum(curves[s][n] for s, n in q)
            and score == cost + h * delta
            and sum(n for _, n in q) == t,
            "Quota witness",
        )
    return solutions


def allocate(frontier, video):
    data = defaultdict(lambda: defaultdict(list))
    for r in frontier:
        v = data[r["method"]][r["seq"]]
        check(len(v) == int(r["k"]), "Missing increment")
        v.append(int(r["cost"]))
    groups = defaultdict(dict)
    for r in video:
        m, s = r["method"], r["seq"]
        v = data[m].get(s, [0])
        check(len(v) == int(r["auto"]) + 1, "Wrong capacity")
        for node in (r["node"], "all"):
            groups[m, node][s] = v
    stats = []
    alloc = []
    for (m, node), curves in sorted(groups.items()):
        nominal = optima(curves, 0)
        cap = max(nominal)
        for pp in (0, 2, 5):
            delta = pp * UNIT // 100
            opts = optima(curves, delta) if pp else nominal
            k = max(t for t, z in opts.items() if z[0] <= t * LIMIT)
            score, h, cost, quota = opts[k]
            ref = nominal[k]
            check(score <= ref[2] + delta * ref[1], "Suboptimal robust cost")
            stats.append(
                {
                    "method": m,
                    "node": node,
                    "pp": pp,
                    "capacity": cap,
                    "volume": k,
                    "largest": h,
                    "cost": cost,
                    "stressed": score,
                    "same_volume_cost": ref[2],
                    "same_volume_largest": ref[1],
                    "same_volume_stressed": ref[2] + delta * ref[1],
                    "same_volume_meets": int(ref[2] + delta * ref[1] <= k * LIMIT),
                }
            )
            for rule, q in (("minimax", quota), ("minimum", ref[3])):
                alloc.extend(
                    {
                        "method": m,
                        "node": node,
                        "pp": pp,
                        "rule": rule,
                        "seq": s,
                        "volume": n,
                    }
                    for s, n in q
                )
    return {"allocations": alloc, "stress": stats}


def observe(cache, folder, tables):
    # Join labels only after the quota and within-camera choices are frozen.
    import pandas as pd

    from motion25_eval import counts, equal_volume, price
    from scene25_fit import PAIR, cached

    scores = cached(cache / "pred", "scores")
    frozen = pd.read_csv(cache / "frozen.csv")
    check(frozen[PAIR].equals(scores[PAIR]), "Pair order")
    by = defaultdict(list)
    for r in tables["allocations"]:
        by[r["method"], r["node"], r["pp"], r["rule"]].append((r["seq"], r["volume"]))
    prices = {
        (r["method"], r["seq"], int(r["k"])): int(r["cost"])
        for r in read(folder / "frontier.csv")
    }
    answers = {}
    summary = []
    for row in tables["stress"]:
        m, node, pp = row["method"], row["node"], row["pp"]
        for rule in ("minimax", "minimum"):
            ids = []
            for s, n in by[m, node, pp, rule]:
                if (m, s, n) not in answers:
                    a = scores.loc[scores.seq.eq(s) & frozen[m], PAIR].assign(
                        p=scores[m]
                    )
                    u = equal_volume(a, n)
                    check(
                        len(u) == n
                        and u.old.nunique() == u.new.nunique() == n
                        and sum(price(p) for p in u.p) == prices[m, s, n] <= n * LIMIT,
                        "No optimal witness",
                    )
                    answers[m, s, n] = list(u.index)
                ids.extend(answers[m, s, n])
            check(len(set(ids)) == len(ids) == row["volume"], "Repeated item")
            b = frozen.loc[ids].assign(p=scores.loc[ids, m])
            summary.append(dict(method=m, node=node, pp=pp, rule=rule, **counts(b)))
    pd.DataFrame(summary).to_csv(
        folder / "stress" / "observed.csv",
        index=False,
        mode="x",
        float_format="%.12g",
        lineterminator="\n",
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--cache", type=Path)
    a = p.parse_args()
    tables = allocate(read(a.report / "frontier.csv"), read(a.report / "video.csv"))
    write_new(a.report / "stress", tables)
    if a.cache:
        observe(a.cache, a.report, tables)
