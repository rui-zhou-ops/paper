"""25L. Post-freeze structural diagnosis, without opening the reference labels."""

from argparse import ArgumentParser
from collections import defaultdict
from itertools import product
from pathlib import Path

from capacity import LIMIT, check, profile, read, write_new
from joint25 import bitset, components
from select25_opt import MODELS, allocation, frozen, price


def pareto(states):
    kept = []
    for row in sorted(states):
        if not kept or row[1] < kept[-1][1]:
            kept.append(row)
    return kept


def exact(w, u, cap):
    """At each nominally feasible size minimize support loss under direct budget."""
    edges = sorted(w)
    check(set(w) == set(u), "Different graphs")
    if not cap:
        return [0]
    dp = {0: [(0, 0)]}
    for mask, _ in components(edges):
        items = [edges[i] for i in bitset(mask)]
        choices = defaultdict(list)
        for keep in product((False, True), repeat=len(items)):
            a = [e for e, yes in zip(items, keep, strict=True) if yes]
            k = len(a)
            if k > cap or len({e[0] for e in a}) != k or len({e[1] for e in a}) != k:
                continue
            choices[k].append((sum(w[e] for e in a), sum(u[e] for e in a)))
        stage = defaultdict(list)
        for k, z in choices.items():
            options = pareto(z)
            for n, states in dp.items():
                if n + k <= cap:
                    stage[n + k].extend(
                        (p + x, q + y)
                        for p, q in states
                        for x, y in options
                        if p + x <= cap * LIMIT
                    )
        dp = {n: pareto(a) for n, a in stage.items()}
    return [min(q for p, q in dp[k] if p <= k * LIMIT) for k in range(cap + 1)]


def load(rows):
    data = defaultdict(dict)
    for r in rows:
        s = data[r["model"]].setdefault(r["seq"], [])
        check(len(s) == int(r["k"]), "K order")
        s.append(tuple(int(r[k]) for k in ("cost", "lower", "actual_proxy")))
    return data


def certificates(run):
    from scipy.special import expit

    from select25_freeze import read_scores

    s = read_scores(run / "fit/scores.csv")
    tables = load(read(run / "report/curves.csv"))
    records = []
    for m in MODELS:
        for seq, t in tables[m].items():
            a = s[s.seq.eq(seq)]
            pairs = {(r.old, r.new): r.Index for r in a.itertuples()}
            w = frozen({e: expit(s.at[i, m]) for e, i in pairs.items()})
            u = {e: price(s.at[pairs[e], "q"]) for e in w}
            cap = len(t) - 1
            joint = exact(w, u, cap)
            # Dual lower bound for any cardinality-k matching under the direct budget.
            # Multipliers 0, 1/4, 1, 4 are a fixed diagnostic grid.
            dual = [0] * (cap + 1)
            for a, b in ((0, 1), (1, 4), (1, 1), (4, 1)):
                c = profile({e: b * u[e] + a * w[e] for e in w})[: cap + 1]
                dual = [
                    max(x, (val - a * k * LIMIT + b - 1) // b)
                    for k, (x, val) in enumerate(zip(dual, c, strict=True))
                ]
            for k, (_, low, h) in enumerate(t):
                check(low <= dual[k] <= joint[k] <= h, "Invalid sandwich")
                records.append(
                    {
                        "model": m,
                        "seq": seq,
                        "k": k,
                        "dual": dual[k],
                        "conditional": joint[k],
                    }
                )
    return records


def aggregate(curves, cert, video):
    data = load(curves)
    node = {r["seq"]: r["node"] for r in video}
    bounds = {
        (r["model"], r["seq"], int(r["k"])): (int(r["dual"]), int(r["conditional"]))
        for r in cert
    }
    out = []
    for m, d in sorted(data.items()):
        for batch in sorted(set(node.values())):
            by = {s: t for s, t in d.items() if node[s] == batch}
            capacities = {}
            for name in ("lower", "dual", "conditional", "fixed_matching"):
                subset = {}
                for s, t in by.items():
                    costs = []
                    for k, (p, low, h) in enumerate(t):
                        a, b = bounds[m, s, k]
                        check(low <= a <= b <= h, "Proxy ordering")
                        z = {
                            "lower": low,
                            "dual": a,
                            "conditional": b,
                            "fixed_matching": h,
                        }[name]
                        costs.append((p, z, h))
                    subset[s] = costs
                taken = allocation(subset, "G")
                capacities[name] = sum(taken.values())
            n = sum(len(v) - 1 for v in by.values())
            check(
                n
                >= capacities["lower"]
                >= capacities["dual"]
                >= capacities["conditional"]
                >= capacities["fixed_matching"],
                "Capacity order",
            )
            out.append(dict(model=m, node=batch, nominal=n, **capacities))
    return out


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    folder = p.parse_args().run
    rows = certificates(folder)
    out = folder / "report"
    write_new(
        out / "structure",
        {
            "certificates": rows,
            "capacities": aggregate(
                read(out / "curves.csv"), rows, read(out / "video.csv")
            ),
        },
    )
