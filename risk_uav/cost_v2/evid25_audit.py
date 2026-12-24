"""25N. Verify public tables, integer certificates and independent relaxations."""

import itertools
from argparse import ArgumentParser
from collections import defaultdict
from math import isclose
from pathlib import Path

from capacity import LIMIT, RESULTS, check, read
from evid25_core import ARMS, BASE, soft_weights
from evid25_core import HEADS as EVENTS
from evid25_tables import derive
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
        if r.get("method", r.get("after"))[0] != "U":
            check(
                int(r["inverted"]) == 0
                and float(r["forecast_unknown"])
                <= float(r["forecast_strict"]) + 1e-8
                <= n - float(r["expected_direct"]) + 2e-8,
                "Nested losses",
            )


def stats_tables(folder):
    for name, n in (
        ("summary", 50),
        ("video", 240),
        ("diagnostics", 350),
        ("equal", 100),
        ("changes", 200),
    ):
        rows = read(folder / (name + ".csv"))
        check(len(rows) == n, name)
        for r in rows:
            stats(r)
    diag = index(read(folder / "diagnostics.csv"), "method", "node", "subset")
    eq = index(read(folder / "equal.csv"), "method", "node", "quota")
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
            for key in ("M_high", "M_P", "M_AST"):
                for col in COUNTS:
                    check(
                        diag[a, node, key][col] == diag["B", node, key][col],
                        "Fixed mask",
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
    m = index(read(RESULTS / "nest25/summary.csv"), "method", "node")
    check(
        len(m) == 60
        and (m["P", "all"]["failed"], m["P", "all"]["auto"]) == ("7", "112"),
        "M history",
    )
    return table, video


def evidence(folder, diag, table):
    w = index(
        read(folder / "weights.csv"), "held", "features", "band", "fragile", "head"
    )
    check(len(w) == 144, "Weight cells")
    rank = index(read(folder / "rankers.csv"), "held", "features", "covariate")
    check(len(rank) == 80, "Ranker design")
    for held, feature, head in itertools.product(NODES, ("plain", "relative"), EVENTS):
        cells = [
            v for (h, m, _, _, t), v in w.items() if (h, m, t) == (held, feature, head)
        ]
        n = int(diag["B", held, "all"]["auto"])
        check(
            sum(int(r["apply"]) for r in cells) == n
            and sum(int(r["n"]) for r in cells) == 5510 - n,
            "Fold sizes",
        )
        for x in cells:
            mean = float(x["parent_sse"]) / int(x["parent_n"])
            same(
                soft_weights((float(x["sse"]),) * 3, int(x["n"]), (mean,) * 3)[0],
                x["weight"],
            )
        check(
            sum(int(x["n"]) for x in cells if x["band"] != "0")
            == int(rank[held, feature, "direct"]["n"]),
            "Ranking pool",
        )
    s = index(read(folder / "bias/sources.csv"), "node", "method", "subset")
    check(len(s) == 600, "Sources")
    for (n, a, key), x in s.items():
        u = int(x["unknown"])
        both = int(x["both"])
        check(
            int(x["old_only"]) + int(x["new_only"]) + both == u
            and sum(
                int(x[t])
                for t in ("mixed", "assignment", "below50", "sparse", "disjoint")
            )
            == u + both,
            "Endpoint decomposition",
        )
        if key in ("high", "selected"):
            check(
                x["n"] == diag[a, n, key]["auto"]
                and x["unknown"] == diag[a, n, key]["unknown"],
                "Mask counts",
            )
        for split in {
            "high": ("high_in", "high_out"),
            "selected": ("high_in", "budget_in"),
        }.get(key, ()):
            check(int(s[n, a, split]["n"]) <= int(x["n"]), "Mask inclusion")
        if key == "selected":
            for one, two in (("high_in", "budget_in"), ("P_kept", "P_added")):
                for col in (
                    "n",
                    "strict_failed",
                    "unknown",
                    "direct",
                    "skip",
                    "pred_unknown",
                    "pred_direct",
                ):
                    same(x[col], float(s[n, a, one][col]) + float(s[n, a, two][col]))
    strata = index(
        read(folder / "bias/strata.csv"), "node", "method", "subset", "signal", "flag"
    )
    check(len(strata) == 1400, "Strata size")
    for (n, a, k, j, flag), x in strata.items():
        if flag == "0":
            for col, d in (
                ("n", "auto"),
                ("unknown", "unknown"),
                ("direct", "direct"),
                ("pred_direct", "expected_direct"),
            ):
                same(
                    float(x[col]) + float(strata[n, a, k, j, "1"][col]),
                    diag[a, n, k][d],
                )
    for r in read(folder / "bias/cross.csv"):
        t = table[r["chosen"], r["node"]]
        check(t["auto"] == r["n"] and t["direct"] == r["direct"], "Policy mask")
        if r["chosen"] == r["score"]:
            same(t["expected_direct"], r["pred_direct"])
    changes = index(read(folder / "changes.csv"), "node", "before", "after", "part")
    for n, a, b, key in changes:
        if key == "kept":
            for arm, label in ((a, "lost"), (b, "added")):
                for col in COUNTS:
                    same(
                        table[arm, n][col],
                        int(changes[n, a, b, "kept"][col])
                        + int(changes[n, a, b, label][col]),
                    )
    ranks = index(read(folder / "ranking.csv"), "method", "node")
    for a, group in itertools.product(ARMS, ("high", "video", "event")):
        nr, auc = group + "_pairs", group + "_auc"
        n = sum(int(ranks[a, j][nr]) for j in NODES)
        same(n, ranks[a, "all"][nr])
        same(
            sum(float(ranks[a, j][auc] or 0) * int(ranks[a, j][nr]) for j in NODES) / n,
            ranks[a, "all"][auc],
        )


def bounds(folder, video):
    env = index(read(folder / "bounds/envelope.csv"), "seq", "before")
    check(len(env) == 96, "Weight envelopes")
    cert = defaultdict(list)
    for x in read(folder / "bounds/certificates.csv"):
        c = cert[x["seq"], x["before"], x["bound"]]
        k, w = int(x["k"]), int(x["cost"])
        check(k == len(c) and int(x["feasible"]) == int(w <= k * LIMIT), "Bound curve")
        c.append(w)
    for (seq, a), r in env.items():
        for key in ("lower", "upper"):
            same(
                max(i for i, c in enumerate(cert[seq, a, key]) if c <= i * LIMIT),
                r[key],
            )
        for field, name in (("equal", a), ("weighted", r["after"])):
            check(
                int(r["lower"]) <= int(r[field]) <= int(r["upper"])
                and r[field] == video[name, seq]["auto"],
                "Enclosed",
            )
    cr = index(read(folder / "bounds/crossings.csv"), "seq", "before", "line")
    check(len(cr) == 192, "Threshold records")
    for (s, a, t), x in cr.items():
        check(
            x["interior"] == "0"
            and sum(int(x[k]) for k in ("always", "lost", "enter", "never"))
            == int(video[a, s]["eligible"]),
            "Single crossing",
        )
        if float(t) == 0.5:
            for arm, k in ((a, "lost"), (x["after"], "enter")):
                same(int(x["always"]) + int(x[k]), video[arm, s]["screen"])
    endpoint = index(read(folder / "menu/endpoints.csv"), "seq", "menu", "bound", "k")
    menu = index(read(folder / "menu/menu.csv"), "seq", "menu")
    check(len(endpoint) == 480 and len(menu) == 120, "Menu sizes")
    for (s, a), x in menu.items():
        check(x["lo"] == x["hi"], "Bracket closure")
        for bound, step in itertools.product(("lo", "hi"), (0, 1)):
            k = int(x[bound]) + step
            z = endpoint[s, a, bound, str(k)]
            check(
                (z["cost"] != "" and int(z["cost"]) <= k * LIMIT)
                == (step == 0)
                == bool(int(z["feasible"])),
                "Endpoints",
            )
        if a in BASE:
            check(env[s, a]["upper"] == x["hi"], "Menu consistency")
    return menu


def budgets(folder, menu, table):
    # Recompute batch min-plus curves with a new recurrence on public tables.
    floor = defaultdict(list)
    for x in read(folder / "posthoc/oracle.csv"):
        t = floor[x["seq"]]
        k = int(x["k"])
        check(
            k == len(t) and 0 <= int(x["free"]) <= int(x["floor"]) <= k,
            "Conditional failure",
        )
        t.append(int(x["floor"]))
    credit = {
        k[0]: v for k, v in index(read(folder / "credit/credit.csv"), "seq").items()
    }
    mx = {
        k[0]: v for k, v in index(read(folder / "posthoc/extreme.csv"), "seq").items()
    }
    check(set(mx) == set(floor) == set(credit) and len(mx) == 24, "Post hoc roster")
    for s, x in mx.items():
        c = credit[s]
        k = len(floor[s]) - 1
        ok = max(i - v for i, v in enumerate(floor[s]))
        check(
            k == int(x["maximum"]) == int(menu[s, "edge"]["hi"])
            and floor[s][-1] <= int(x["failed"]) <= k,
            "Extreme point",
        )
        check(
            0 <= int(c["remaining"]) and ok <= int(c["ceiling"]) <= int(c["available"]),
            "Credit",
        )
        if int(c["ceiling"]) < int(c["available"]):
            check(int(c["next_cost"]) > int(c["remaining"]), "Next increment")
    total = index(read(folder / "posthoc/batch.csv"), "node", "k")
    for node in NODES:
        best = [0]
        for s, x in sorted(mx.items(), reverse=True):
            if x["node"] != node:
                continue
            col = floor[s]
            best = [
                min(
                    best[k - i] + col[i]
                    for i in range(max(0, k + 1 - len(best)), min(k + 1, len(col)))
                )
                for k in range(len(best) + len(col) - 1)
            ]
        for k, f in enumerate(best):
            z = total[node, str(k)]
            t = int(table["B", node]["fixed"]) + 1
            check(
                (
                    int(z["minimum_failed"]),
                    int(z["target"]),
                    int(z["allowed"]),
                    int(z["attainable_in_relaxation"]),
                )
                == (f, t, k // 10, int(k >= t and 10 * f <= k)),
                "Joint bound",
            )
    check(
        len(total) == sum(len(x) - 1 for x in floor.values()) + 4, "Batch curve lengths"
    )


def audit(folder):
    from xml.etree import ElementTree

    from evid25_plot import figure

    svg = (folder / "overview.svg").read_text(encoding="utf8")
    ElementTree.fromstring(svg)
    check(figure(folder) == svg, "Plot")
    diag = stats_tables(folder)
    table, video = curves(folder, diag)
    evidence(folder, diag, table)
    menu = bounds(folder, video)
    budgets(folder, menu, table)
    for key, rows in derive(folder).items():
        check(
            read(folder / "analysis" / (key + ".csv"))
            == [{k: str(v) for k, v in x.items()} for x in rows],
            "Derived " + key,
        )
    print(
        "25N public checks passed, pooled and batch passes:",
        [(a, n) for (a, n), t in table.items() if t["passes"] == "True"],
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, default=RESULTS / "evid25")
    audit(p.parse_args().report)
