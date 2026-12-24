"""25M. Audit the published aggregates only. Standard library, no private inputs."""

import itertools
from argparse import ArgumentParser
from collections import defaultdict
from math import ceil, isclose
from pathlib import Path
from xml.etree import ElementTree

from capacity import LIMIT, RESULTS, check, read
from nest25_core import ARMS, EVENTS, STEPS
from nest25_plot import figure
from nest25_tables import derive
from select25_audit import historical

NODES = ("19", "20", "21", "22")
COUNTS = ("auto", "failed", "unknown", "wrong", "returns", "skip", "direct")


def same(x, y):
    check(isclose(float(x), float(y), abs_tol=1e-8, rel_tol=1e-9), "Value mismatch")


def index(rows, *keys):
    t = {tuple(r[k] for k in keys): r for r in rows}
    check(len(t) == len(rows), "Duplicate row")
    return t


def stats(r):
    n, f, u, w, b, s, d = [int(r[k]) for k in COUNTS]
    check(
        min(n, f, u, w, b, s, d) >= 0 and n == d + f + s and f == u + w + b, "Outcomes"
    )
    if n:
        same(r["risk"], f / n)
        same(r["observed_loss"], 1 - d / n)
        same(r["predicted_loss"], 1 - float(r["expected_direct"]) / n)
        if "direct_se" in r:
            same(r["brier"], float(r["direct_se"]) / n)
        if "mean_three_se" in r:
            same(r["mean_three_se"], sum(float(r[e + "_se"]) for e in EVENTS) / (3 * n))
    else:
        check(
            not any(r[k] for k in ("risk", "predicted_loss", "observed_loss", "brier")),
            "Empty set",
        )
    if "inverted" in r:
        check(0 <= int(r["above_known"]) <= int(r["inverted"]) <= n, "Order counts")
        if r["method"][0] != "A":
            check(
                int(r["inverted"]) == 0
                and float(r["forecast_unknown"])
                <= float(r["forecast_strict"]) + 1e-8
                <= n - float(r["expected_direct"]) + 2e-8,
                "Nested losses",
            )


def stats_tables(folder):
    for name, count in (
        ("summary", 60),
        ("video", 288),
        ("diagnostics", 240),
        ("equal", 120),
        ("changes", 75),
        ("transfer", 8),
    ):
        records = read(folder / (name + ".csv"))
        check(len(records) == count, "Table size " + name)
        for row in records:
            stats(row)
    diag = index(read(folder / "diagnostics.csv"), "method", "node", "subset")
    eq = index(read(folder / "equal.csv"), "method", "node", "quota")
    for row in read(folder / "projection.csv"):
        a, node = row["method"], row["node"]
        p = "P" + a[1:]
        x = diag[a, node, "all"]
        y = diag[p, node, "all"]
        check(int(row["changed"]) == int(x["inverted"]), "Projection count")
        for col, fields in (("gain3", EVENTS), ("gain_direct", ("direct",))):
            same(
                row[col], sum(float(x[j + "_se"]) - float(y[j + "_se"]) for j in fields)
            )
        check(
            float(row["gain3"]) + 1e-8 >= float(row["move"]) >= 0, "Pythagorean bound"
        )
    for row in read(folder / "conditional.csv"):
        head = row["head"]
        d = diag[row["method"], row["node"], row["subset"]]
        counts = [
            int(d["auto"]),
            int(d["auto"]) - int(d["unknown"]),
            int(d["auto"]) - int(d["failed"]),
            int(d["direct"]),
        ]
        j = STEPS.index(head)
        check(
            int(row["group"]) == counts[0]
            and counts[j : j + 2] == [int(row["n"]), int(row["positive"])],
            "Subpopulation",
        )
        if head == "q":
            same(float(row["forecast"]) + float(d["forecast_unknown"]), counts[0])
            same(row["error2"], d["known_se"])
    for a in ARMS:
        allrows = diag[a, "all", "all"]
        check(
            tuple(int(allrows[k]) for k in COUNTS)
            == (5510, 4814, 2090, 2724, 0, 135, 561),
            "Reference totals",
        )
        for q, n in (("fixed", 264), ("orig", 86)):
            check(int(eq[a, "all", q]["auto"]) == n, "Quota")
            for event in COUNTS:
                check(
                    int(eq[a, "all", q][event])
                    == sum(int(eq[a, x, q][event]) for x in NODES),
                    "Quota sums",
                )
        for node in (*NODES, "all"):
            for col in COUNTS:
                check(
                    diag[a, node, "anchor"][col] == diag["AST", node, "selected"][col],
                    "Fixed AST",
                )
    return diag


def curves(folder, diag):
    roster = historical()
    archived = read(RESULTS / "select25/summary.csv")
    check(len(index(archived, "method", "node")) == 90, "L history")
    table = index(read(folder / "summary.csv"), "method", "node")
    video = index(read(folder / "video.csv"), "method", "seq")
    costs = defaultdict(list)
    for x in read(folder / "curves.csv"):
        c = costs[x["method"], x["seq"]]
        k, w = int(x["k"]), int(x["cost"])
        check(k == len(c) and int(x["feasible"]) == int(w <= k * LIMIT), "Curve")
        c.append(w)
    check(set(costs) == set(video), "Curve list")
    for a in ARMS:
        for seq in roster:
            x = video[a, seq]
            c = costs[a, seq]
            diff = [b - u for u, b in itertools.pairwise(c)]
            check(
                c[0] == 0 and diff == sorted(diff) and min(diff, default=0) >= 0,
                "Convexity",
            )
            n = max(k for k, w in enumerate(c) if w <= k * LIMIT)
            check(
                int(x["auto"])
                == n
                <= int(x["frozen"])
                <= int(x["screen"])
                <= int(x["eligible"]),
                "Maximal capacity",
            )
            same(n * float(x["predicted_loss"] or 0), c[n] / (10 * LIMIT))
        for node, fixed in zip((*NODES, "all"), (115, 35, 63, 51, 264), strict=True):
            t = table[a, node]
            rows = [
                video[a, s]
                for s in roster
                if node == "all" or video[a, s]["node"] == node
            ]
            for k in (*COUNTS, "fixed", "events", "manual", "expected_direct"):
                same(t[k], sum(float(x[k]) for x in rows))
            n = int(t["auto"])
            check(
                int(t["fixed"]) == fixed
                and int(t["events"]) == n + int(t["manual"])
                and str(n > fixed and 10 * int(t["failed"]) <= n) == t["passes"],
                "Target",
            )
            check(
                int(t["active"]) == sum(int(x["auto"]) > 0 for x in rows)
                and int(t["largest"]) == max(int(x["auto"]) for x in rows),
                "Concentration",
            )
            for k in COUNTS:
                check(t[k] == diag[a, node, "selected"][k], "Selected")
    for row in read(folder / "checks/graph.csv"):
        x, a = row["seq"], row["method"]
        check(
            row["before"] == video[a, x]["auto"]
            and row["after"] == video["P" + a[1:], x]["auto"]
            and int(row["before"]) >= int(row["same_graph"]),
            "Repricing",
        )
    return table, video


def bounds(folder, table, video):
    ceilings = read(folder / "bounds/ceilings.csv")
    b = read(folder / "checks/brackets.csv")
    levels = read(folder / "bounds/bounds.csv")
    check(
        len(index(ceilings, "graph", "seq", "head")) == 144
        and len(index(levels, "node", "graph", "head")) == 24,
        "Threshold tables",
    )
    index(b, "node", "seq", "head", "graph", "basis_points")
    for row in levels:
        node, graph, head = (row[k] for k in ("node", "graph", "head"))

        def subset(x, node=node, graph=graph, head=head):
            return x["node"] == node and x["graph"] == graph and x["head"] == head

        parts = list(filter(subset, ceilings))
        seqs = {s for (a, s), x in video.items() if a == "CST" and x["node"] == node}
        check({x["seq"] for x in parts} == seqs, "Video coverage")
        target = int(row["target"])
        check(target == 1 + int(table["CST", node]["fixed"]), "Batch target")
        for part in parts:
            z = [int(part["n" + str(t)]) for t in range(0, 101, 25)]
            check(z == sorted(z) and z[0] >= 0, "Monotone")
            if graph == "frozen":
                check(z[0] == int(video["CST", part["seq"]]["auto"]), "Starting graph")
        n = sum(int(x["n100"]) for x in parts)
        check(
            n == int(row["ceiling"])
            and int(row["start"]) == sum(int(x["n0"]) for x in parts)
            and int(row["deficit"]) == max(0, target - n),
            "Ceiling",
        )
        check(bool(row["required"]) == (n >= target), "Threshold availability")
        if row["required"]:
            hi = ceil(float(row["required"]) * 10000)
            for u in [hi - 1, hi] if hi else [0]:
                block = [x for x in b if subset(x) and int(x["basis_points"]) == u]
                check(
                    {x["seq"] for x in block} == seqs
                    and (sum(int(x["capacity"]) for x in block) >= target) == (u == hi),
                    "Threshold bracket",
                )


def splits(folder, diag, table):
    train = index(read(folder / "calibration.csv"), "training", "scene", "head")
    check(len(train) == 58, "Calibration records")
    for size in (2, 3):
        for ids in itertools.combinations(NODES, size):
            totals = [
                sum(int(diag["CST", j, "all"][z]) for j in ids)
                for z in ("auto", "unknown", "failed", "direct")
            ]
            n, u, f, d = totals
            sizes = {
                "q": (n, n - u),
                "r": (n - u, n - f),
                "d": (n - f, d),
                "y": (n, n - f),
                "p": (n, d),
            }
            for head in STEPS if size == 2 else sizes:
                for flag in ("1",) if size == 2 else ("0", "1"):
                    r = train["-".join(ids), flag, head]
                    check(
                        (int(r["n"]), int(r["positive"])) == sizes[head],
                        "Calibration eligibility",
                    )
    for x in read(folder / "transfer.csv"):
        if x["stage"] == "outer":
            check(all(x[k] == table["CST", x["node"]][k] for k in COUNTS), "Transfer")
    changes = index(read(folder / "changes.csv"), "node", "before", "after", "part")
    for node, a, b, part in changes:
        if part != "kept":
            continue
        for arm, other in ((a, "lost"), (b, "added")):
            records = [changes[node, a, b, k] for k in ("kept", other)]
            for col in COUNTS:
                same(sum(int(x[col]) for x in records), table[arm, node][col])
            field = "old_direct" if arm == a else "expected_direct"
            same(
                sum(float(x[field]) for x in records),
                table[arm, node]["expected_direct"],
            )


def audit(folder):
    diag = stats_tables(folder)
    table, video = curves(folder, diag)
    splits(folder, diag, table)
    bounds(folder, table, video)
    for name, derived in derive(folder).items():
        check(
            read(folder / "analysis" / (name + ".csv"))
            == [{k: str(v) for k, v in row.items()} for row in derived],
            "Derived " + name,
        )
    svg = (folder / "overview.svg").read_text(encoding="utf8")
    ElementTree.fromstring(svg)
    check(figure(read(folder / "summary.csv")) == svg, "Chart")
    print(
        "25M public audit OK. Pooled passes:",
        sum(x["passes"] == "True" for x in table.values() if x["node"] == "all"),
    )
    print(
        "Batch passes:",
        [(a, n) for (a, n), r in table.items() if n != "all" and r["passes"] == "True"],
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, default=RESULTS / "nest25")
    audit(p.parse_args().report)
