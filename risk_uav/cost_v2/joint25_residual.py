"""Positive residual cost after an idealized edit, on the original frozen graph."""

import argparse
from collections import defaultdict
from fractions import Fraction
from heapq import merge
from pathlib import Path

from capacity import LIMIT, UNIT, RESULTS, read, write_new, check
from joint25 import Graph, bitset
from joint25_audit import DEST, checked
from joint25_local import data

LEVELS = (0, 1, 5, 10)


def residual(costs, c):
    """Smallest d and largest common floor (in ticks) at that d if c=0."""
    t = len(costs)
    balance = t * LIMIT - sum(costs)
    d = 0
    while balance < 0:
        d += 1
        balance += max(0, costs[-d] - c)
    crit = Fraction(balance, d) if d else Fraction(UNIT)
    return d, crit


def per_video(g, cap):
    # At EXACT t,j the cheapest items of each color dominate in order statistics.
    best = {}
    for m in g.packs:
        ok, bad = [
            sorted(g.w[i] for i in bitset(m) if g.f[i] == color) for color in (0, 1)
        ]
        for j in range(min(cap, len(bad)) + 1):
            for a in range(len(ok) + 1):
                w = list(merge(ok[:a], bad[:j]))
                d, c = residual(w, 0)
                values = (d, -c) + tuple(
                    residual(w, level * UNIT // 100)[0] for level in LEVELS[1:]
                )
                key = a + j, j
                if key in best:
                    last = best[key]
                    values = min(values[:2], last[:2]) + tuple(
                        map(min, values[2:], last[2:])
                    )
                best[key] = values
    # A smaller j dominates only when all edit counts AND the tolerance suffice.
    seen = {}
    result = []
    for (t, j), (d, neg, one, five, ten) in sorted(best.items()):
        v = (d, neg, one, five, ten)
        if any(all(x <= y for x, y in zip(prev, v)) for prev in seen.get(t, [])):
            continue
        seen.setdefault(t, []).append(v)
        result.append(
            dict(
                t=t,
                j=j,
                d0=d,
                c_num=-neg.numerator,
                c_den=neg.denominator,
                d1=one,
                d5=five,
                d10=ten,
            )
        )
    return result


def across(groups, level, maxsize):
    # Minimize d, then maximize the bottleneck residual tolerance at c=0.
    acc = {(0, 0): (0, -UNIT)}
    for rows in groups:
        nxt = {}
        for (k, j), (d, neg) in acc.items():
            for r in rows:
                t, b = k + r["t"], j + r["j"]
                if t > maxsize or b > maxsize // 10:
                    continue
                score = d + r["d" + str(level)]
                if (t, b) in nxt and nxt[t, b][0] < score:
                    continue
                tol = max(neg, -r["crit"]) if level == 0 else 0
                if (t, b) not in nxt or (score, tol) < nxt[t, b]:
                    nxt[t, b] = (score, tol)
        acc = {}
        best = {}
        for (t, b), v in sorted(nxt.items()):
            if t not in best or v < best[t]:
                acc[t, b] = v
                best[t] = v
    return {t: v for (t, b), v in sorted(acc.items()) if t and 10 * b <= t}


def replay(rows):
    summary = []
    for node in (24, 25):
        refs = {
            int(r["t"]): int(r["joint"])
            for r in read(DEST / "frontier.csv")
            if int(r["node"]) == node
        }
        tables = defaultdict(list)
        for r in rows:
            if int(r["node"]) != node:
                continue
            value = {k: int(v) for k, v in r.items() if k != "seq"}
            value["crit"] = Fraction(value["c_num"], value["c_den"])
            check(
                0 <= value["crit"] <= UNIT
                and 0
                <= value["d0"]
                <= value["d1"]
                <= value["d5"]
                <= value["d10"]
                <= value["t"],
                "Floor order",
            )
            tables[r["seq"]].append(value)
        fronts = [across(tables.values(), level, max(refs)) for level in LEVELS]
        check(
            {t: v[0] for t, v in fronts[0].items()} == refs, "Zero floor disagreement"
        )
        for r in read(RESULTS / "transfer25/targets.csv"):
            if int(r["node"]) == node:
                t = int(r["auto"])
                crit = Fraction(-fronts[0][t][1], UNIT)
                summary.append(
                    dict(
                        node=node,
                        volume=t,
                        d0=refs[t],
                        critical_num=crit.numerator,
                        critical_den=crit.denominator,
                        critical_pct=f"{float(100*crit):.8f}",
                        **{
                            "d" + str(l): f[t][0]
                            for l, f in zip(LEVELS[1:], fronts[1:])
                        },
                    )
                )
    return summary


def build(base):
    out = []
    for node in (24, 25):
        cap = (
            sum(
                int(r["max_size"])
                for r in read(DEST / "graphs.csv")
                if int(r["node"]) == node
            )
            // 10
        )
        for s, graph, bad in data(base, node):
            for row in per_video(Graph(graph["frozen"], bad), cap):
                out.append(dict(node=node, seq=s, **row))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--new", type=Path)
    args = parser.parse_args()
    folder = DEST / "sensitivity"
    if args.new:
        check(
            args.base and not args.new.exists(),
            "Need local archives and a new output path",
        )
    inputs = build(args.base) if args.base else read(folder / "states.csv")
    tables = dict(states=inputs, summary=replay(inputs))
    if args.new:
        write_new(args.new, tables)
    else:
        checked(folder, tables)
    for r in tables["summary"]:
        print(r)
