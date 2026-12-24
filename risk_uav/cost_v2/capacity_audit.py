"""Node 25A. Public arithmetic checks, frontiers and post hoc bounds. No local data."""

from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from capacity import (
    LIMIT,
    NAMES,
    PUBLIC,
    RESULTS,
    STAGES,
    UNIT,
    attainable,
    capacity,
    check,
    differences,
    frontier,
    read,
    write_new,
)


def number(x):
    return f"{float(x):.10f}"


def history(node):
    home = RESULTS / NAMES[node]
    main = home / "analysis"
    baseline = main if node == 23 else home / "legacy"
    legacy = read(baseline / "automatic.csv")
    check(len(legacy) == (164 if node == 23 else 41), "Legacy controls")
    row_id = "all" if node == 23 else str(node)
    totals = {r["method"]: r for r in read(main / "summary.csv") if r["node"] == row_id}
    details = defaultdict(dict)
    for r in read(main / "by_video.csv"):
        check(r["method"] not in details[r["seq"]], "Duplicate archive entry")
        details[r["seq"]][r["method"]] = r
    check(len(totals) == 23 and len(details) == {23: 24, 24: 5, 25: 8}[node], "Archive")
    fields = "events auto manual correct unknown wrong returns skips direct".split()
    for name, row in totals.items():
        for key in fields:
            check(
                int(row[key]) == sum(int(d[name][key]) for d in details.values()),
                f"{name} {key} totals",
            )
        for r in [row] + [d[name] for d in details.values()]:
            n, a, h, c, u, w, b, skip, direct = [int(r[f]) for f in fields]
            check(
                n == a + h and a == c + u + w + b and direct + skip == c, "Accounting"
            )
            check(
                abs(float(r["strict"]) - (a - c) / a) < 1e-9 if a else not r["strict"],
                "Strict rate or empty set",
            )
    out = dict(node=node, videos=len(details), events=int(totals["net"]["events"]))
    for m in ("fixed2", "score", "count", "net"):
        row = totals[m]
        out[m] = int(row["auto"])
        out[m + "_fail"] = out[m] - int(row["correct"])
    out["target"] = out["fixed2"] + 1
    out["shortfall"] = out["target"] - out["count"]
    out["manual_min"] = out["events"] - out["count"]
    return out, details


def check_cells(t, g, pred):
    """Reconstruct marginal costs and independently verify by a 0/1 knapsack DP."""
    w = {(k - j, j): c for (k, j), c in t.items()}
    a = max(i for i, _ in w)
    b = max(j for _, j in w)
    check(a + b == g["surviving"] and len(w) == (a + 1) * (b + 1), "Incomplete cells")
    costs = []
    for fail, values in enumerate(
        ([w[i, 0] for i in range(a + 1)], [w[0, j] for j in range(b + 1)])
    ):
        delta = differences(values)
        check(values[0] == 0 and delta == sorted(delta), "Class order")
        check(
            all(0 <= x <= min(UNIT // 2, LIMIT + g["credit_ticks"]) for x in delta),
            "Retained edge bound",
        )
        costs.extend((x, fail) for x in delta)
    check(sum(x <= LIMIT for x, _ in costs) == g["high"], "High count")
    check(sum(max(0, LIMIT - x) for x, _ in costs) == g["credit_ticks"], "Credit")
    dp = {(0, 0): 0}
    for cost, fail in costs:
        for (k, j), v in list(dp.items()):
            key = k + 1, j + fail
            dp[key] = min(v + cost, dp.get(key, v + cost))
    check(dp == t, "Subset DP disagrees")
    for k in range(len(costs) + 1):
        check(
            min(c for (n, _), c in dp.items() if n == k) == pred[k],
            "Disjoint prefix and matching disagree",
        )
    check(max(k for (k, _), c in dp.items() if c <= k * LIMIT) == capacity(pred), "K")


def verify_global(r, target, pooled, minimax):
    check(r["target"] == target and 0 < r["k"] < target <= r["edges"], "Relaxed target")
    check(
        r["at_k"] <= r["k"] * LIMIT and r["next_k"] > (r["k"] + 1) * LIMIT,
        "Unconstrained crossing",
    )
    check(
        r["at_target"] <= pooled[target] <= target * minimax[target - 1],
        "Relaxation order",
    )


def by_key(path, keys):
    out = defaultdict(list)
    for row in read(path):
        k = tuple(row.pop(f) for f in keys)
        out[k].append({c: int(v) for c, v in row.items()})
    return out


def analyze(folder):
    profiles = by_key(folder / "curves.csv", ["node", "seq", "stage"])
    graphs = by_key(folder / "graphs.csv", ["node", "seq", "stage"])
    classified = by_key(folder / "cells.csv", ["node", "seq"])
    relax = by_key(folder / "relaxation.csv", ["node"])
    tables = defaultdict(list)
    check(
        len(graphs) == len(profiles) == 39
        and len(classified) == 13
        and len(relax) == 2,
        "Unexpected inputs",
    )
    for node in NAMES:
        hist, videos = history(node)
        tables["history"].append(hist)
        if node == 23:
            continue  # Only aggregate cross-validation scores survive.
        base = RESULTS / NAMES[node] / "analysis"
        ceiling = {r["seq"]: r for r in read(base / "ceilings.csv")}
        calibration = {
            r["target"]: r
            for r in read(base / "calibration.csv")
            if r["model"] == "scene" and r["subset"] == "eligible"
        }
        target = hist["target"]
        (free,) = relax[str(node),]
        previous = {}
        for stage in STAGES:
            all_graphs, preds, strict, direct, joint = [], [], [], [], []
            identity = []
            for seq, methods in sorted(videos.items()):
                key = str(node), seq, stage
                (g,) = graphs[key]
                all_graphs.append(g)
                rows = profiles[key]
                check([r["k"] for r in rows] == list(range(len(rows))), "Missing k")
                p, s, d, i = [
                    [r[c] for r in rows]
                    for c in (
                        "pred_ticks",
                        "strict_min",
                        "direct_min",
                        "incoming_ticks",
                    )
                ]
                q = [r["identity_ticks"] for r in rows]
                check(all(x <= y for x, y in zip(q, p)), "Proxy relaxation")
                identity.append(q)
                check(
                    len(p) - 1
                    <= g["heads"]
                    <= g["events"]
                    == int(methods["net"]["events"]),
                    "Event population",
                )
                check(
                    all(
                        0 <= a <= b <= k and 0 <= h <= w <= k * UNIT
                        for k, (w, a, b, h) in enumerate(zip(p, s, d, i))
                    ),
                    "Matching values",
                )
                check(
                    s.count(0) - 1 <= g["good_heads"]
                    and d.count(0) - 1 <= g["direct_heads"],
                    "Reference capacity",
                )
                k = capacity(p)
                check(k <= g["incoming_k"] <= g["relaxed_k"], "Endpoint relaxation")
                if stage == "eligible":
                    old = ceiling[seq]
                    check(
                        s.count(0) - 1 == int(old["strict_ok"])
                        and d.count(0) - 1 == int(old["direct"]),
                        "Original ceiling",
                    )
                else:
                    for c, old in zip((p, s, d, q), previous[seq]):
                        check(
                            len(c) <= len(old) and all(v >= u for v, u in zip(c, old)),
                            "Subgraph monotonicity",
                        )
                previous[seq] = (p, s, d, q)
                if stage == "frozen":
                    count = methods["count"]
                    check(
                        k == int(count["auto"]) and k >= int(methods["net"]["auto"]),
                        "Archived solver",
                    )
                    if k:
                        check(
                            abs(float(count["predicted_loss"]) - p[k] / (k * UNIT))
                            < 1e-9,
                            "Count tie-break",
                        )
                    cr = classified[str(node), seq]
                    t = {(v["k"], v["strict_fail"]): v["pred_ticks"] for v in cr}
                    check(len(cr) == len(t), "Duplicate cells")
                    check_cells(t, g, p)
                    for m in ("net", "count"):
                        a = int(methods[m]["auto"])
                        b = a - int(methods[m]["correct"])
                        check(t[a, b] <= a * LIMIT, "Archived outcome outside support")
                    joint.append(t)
                    tables["video"].append(
                        dict(
                            node=node,
                            seq=seq,
                            events=g["events"],
                            fixed2=methods["fixed2"]["auto"],
                            score=methods["score"]["auto"],
                            matching=len(p) - 1,
                            high=g["high"],
                            surviving=g["surviving"],
                            k=k,
                            minimum_at_k=number(Fraction(p[k], k * UNIT)) if k else "",
                            minimum_at_next=(
                                number(Fraction(p[k + 1], (k + 1) * UNIT))
                                if k + 1 < len(p)
                                else ""
                            ),
                            net_fail=int(methods["net"]["auto"])
                            - int(methods["net"]["correct"]),
                            strict_zero=s.count(0) - 1,
                            direct_zero=d.count(0) - 1,
                        )
                    )
                preds.append(p)
                strict.append(s)
                direct.append(d)

            def total(col):
                return sum(g[col] for g in all_graphs)

            if stage == "eligible":
                for col, name in (
                    ("good_edges", "strict_ok"),
                    ("direct_edges", "direct"),
                ):
                    check(
                        total(col) == int(float(calibration[name]["matches"]))
                        and total("edges")
                        == int(calibration[name]["n"])
                        == free["edges"],
                        "Reference counts",
                    )
            worst, pooled = frontier(preds)
            identity_worst, _ = frontier(identity)
            _, strict_pool = frontier(strict)
            _, direct_pool = frontier(direct)
            verify_global(free, target, pooled, worst)
            cap = sum(capacity(p) for p in preds)
            check(
                cap == sum(x <= LIMIT for x in worst) <= capacity(pooled) <= free["k"],
                "Budget nesting",
            )
            tables["summary"].append(
                dict(
                    node=node,
                    stage=stage,
                    edges=total("edges"),
                    heads=total("heads"),
                    matching=len(worst),
                    strict_heads=total("good_heads"),
                    direct_heads=total("direct_heads"),
                    strict_zero=strict_pool.count(0) - 1,
                    direct_zero=direct_pool.count(0) - 1,
                    strict_pool_10=capacity(strict_pool, 1),
                    direct_pool_10=capacity(direct_pool, 1),
                    high=total("high"),
                    no_slots_k=total("relaxed_k"),
                    incoming_k=total("incoming_k"),
                    pred_k=cap,
                    pooled_k=capacity(pooled),
                    target=target,
                    min_worst=number(worst[target - 1] / UNIT),
                    min_pooled=number(Fraction(pooled[target], target * UNIT)),
                    identity_only_k=sum(capacity(x) for x in identity),
                    identity_only_min_worst=number(identity_worst[target - 1] / UNIT),
                )
            )
            if stage != "frozen":
                continue
            check(cap == hist["count"], "Historic maximum")
            for k, cost in enumerate(worst, 1):
                tables["frontier"].append(
                    dict(
                        node=node,
                        k=k,
                        min_worst=number(cost / UNIT),
                        min_pooled=number(Fraction(pooled[k], k * UNIT)),
                        feasible=int(cost <= LIMIT),
                    )
                )
            states = attainable(joint)
            check(max(k for k, _ in states) == cap, "Joint bound")
            for k in range(1, cap + 1):
                failures = sorted(b for a, b in states if a == k)
                tables["joint"].append(
                    dict(
                        node=node,
                        k=k,
                        min_fail=min(failures),
                        max_fail=max(failures),
                        distinct=len(failures),
                        allowed=k // 10,
                        possible=int(10 * min(failures) <= k),
                        guaranteed_in_sample=int(10 * max(failures) <= k),
                    )
                )
            bound = max(k for k, b in states if 10 * b <= k)
            tables["boundary"].append(
                dict(
                    node=node,
                    target=target,
                    capacity=cap,
                    joint_max=bound,
                    min_fail_at_capacity=min(b for k, b in states if k == cap),
                    max_fail_at_capacity=max(b for k, b in states if k == cap),
                    joint_min_manual=hist["events"] - bound,
                    high=total("high"),
                    active=sum(len(p) > 1 and capacity(p) > 0 for p in preds),
                    free_k=free["k"],
                    free_min=number(Fraction(free["at_target"], target * UNIT)),
                    min_worst=number(worst[target - 1] / UNIT),
                    min_shift=number((worst[target - 1] - LIMIT) / UNIT),
                )
            )
    return tables


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--profiles", type=Path, default=PUBLIC / "profiles")
    p.add_argument(
        "--out", type=Path, help="New directory. Omit to verify released summaries."
    )
    args = p.parse_args()
    tables = analyze(args.profiles)
    if args.out:
        write_new(args.out, tables)
    else:
        for name, rows in tables.items():
            saved = read(PUBLIC / "analysis" / (name + ".csv"))
            check([{k: str(v) for k, v in r.items()} for r in rows] == saved, name)
    for row in tables["boundary"]:
        print(row)


if __name__ == "__main__":
    main()
