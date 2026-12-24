"""25L public audit. Python standard library, no private data or scores needed."""

from argparse import ArgumentParser
from math import isclose
from pathlib import Path

from capacity import LIMIT, RESULTS, UNIT, check, read
from motion25_audit import controls
from select25_diagnose import public
from select25_joint import aggregate, load
from select25_opt import ARMS, MODELS, allocation, spec
from select25_plot import figure

DEST = RESULTS / "select25"
FIELDS = [
    "events",
    "fixed",
    "manual",
    "cap",
    "floor_strict",
    "floor_unknown",
    "auto",
    "failed",
    "unknown",
    "wrong",
    "returns",
    "skip",
    "direct",
]


def match(rows, out, tag):
    check(rows == [{k: str(x) for k, x in r.items()} for r in out], tag)


def historical():
    roster = controls()
    for folder, n, pairs in [
        ("motion25", 23, {"scene_RT": (101, 8), "stack_CRT": (75, 12)}),
        ("scene25", 17, {"base": (100, 9), "ESAM": (216, 45), "equal_ESM": (229, 42)}),
    ]:
        tab = read(RESULTS / folder / "summary.csv")
        check(
            len(tab) == 5 * n and len({(r["node"], r["method"]) for r in tab}) == 5 * n,
            "Prior controls",
        )
        result = {
            r["method"]: (int(r["auto"]), int(r["failed"]))
            for r in tab
            if r["node"] == "all"
        }
        check(all(result[k] == v for k, v in pairs.items()), "Prior result")
    return set(roster)


def stats(r):
    n, f, u, w, b, t, d = [int(r[k]) for k in FIELDS[6:]]
    check(
        min(n, f, u, w, b, t, d) >= 0 and n == d + t + f and f == u + w + b,
        "Outcome split",
    )
    if n:
        check(
            isclose(float(r["risk"]), f / n, abs_tol=1e-10)
            and isclose(float(r["observed_loss"]), 1 - d / n, abs_tol=1e-10)
            and isclose(
                float(r["predicted_loss"]),
                1 - float(r["expected_direct"]) / n,
                abs_tol=1e-10,
            ),
            "Rates",
        )
    else:
        check(
            not any(r[k] for k in ("risk", "predicted_loss", "observed_loss", "brier")),
            "Empty rate",
        )
    if "cap" in r:
        check(
            int(r["manual"]) + n == int(r["events"])
            and int(r["cap"])
            >= n
            >= f
            >= int(r["floor_strict"])
            >= int(r["floor_unknown"])
            >= 0,
            "Counts",
        )
        check(not n or float(r["predicted_loss"]) <= 0.10000000001, "Predicted risk")


def audit(folder):
    check(
        (folder / "selection.svg").read_text(encoding="utf-8") == figure(folder),
        "Selection figure",
    )
    names = historical()
    video = read(folder / "video.csv")
    results = read(folder / "summary.csv")
    by = {(r["method"], r["seq"]): r for r in video}
    summaries = {(r["method"], r["node"]): r for r in results}
    curves = read(folder / "curves.csv")
    data = load(curves)
    nodes = ("19", "20", "21", "22")
    check(
        len(by) == len(video) == 432
        and len(summaries) == len(results) == 90
        and set(data) == set(MODELS),
        "Shape",
    )
    for arm in ARMS:
        model, guard = spec(arm)
        check(set(data[model]) == names, "Missing cameras")
        for batch in (*nodes, "all"):
            agg = summaries[arm, batch]
            stats(agg)
            cols = {
                s: by[arm, s] for s in names if batch in ("all", by[arm, s]["node"])
            }
            n = int(agg["auto"])
            f = int(agg["failed"])
            check(
                all(
                    sum(int(row[field]) for row in cols.values()) == int(agg[field])
                    for field in FIELDS
                ),
                "Aggregation",
            )
            check(
                str(n > int(agg["fixed"]) and n >= 10 * f) == agg["passes"],
                "Joint target",
            )
            if batch == "all":
                check(
                    int(agg["fixed"]) == 264 and int(agg["events"]) == 2181, "Exposure"
                )
                continue
            quotas = allocation({s: data[model][s] for s in cols}, guard)
            for s, row in cols.items():
                stats(row)
                k = quotas[s]
                t = data[model][s]
                check(
                    k == int(row["auto"])
                    and len(t) - 1 == int(row["cap"]) <= int(row["frozen"]),
                    "Allocation",
                )
                cost = t[k][0]
                check(
                    cost <= k * LIMIT
                    and (
                        not k
                        or isclose(
                            cost / (k * UNIT),
                            float(row["predicted_loss"]),
                            abs_tol=1e-10,
                        )
                    ),
                    "Price",
                )
    for file in ["selection", "strata", "transitions", "hotspots", "rank/equal_volume"]:
        for row in read(folder / (file + ".csv")):
            stats(row)
    selection = {
        (z["node"], z["model"], z["stage"]): z for z in read(folder / "selection.csv")
    }
    for node in ("all", *nodes):
        for m in ("P", "RP", "SP", "RSP", "RSI"):
            a, b, c, d, e = [
                selection[node, m, j]
                for j in ("initial", "repriced", "selected", "lost", "added")
            ]
            for k in FIELDS[6:]:
                check(
                    a[k] == b[k]
                    and int(c[k]) == int(a[k]) - int(d[k]) + int(e[k])
                    and c[k] == summaries[m, node][k],
                    "Set shift",
                )
    for r in read(folder / "rank/decomposition.csv"):
        check(
            int(r["entered"])
            == sum(
                int(r[k]) for k in ("shift_only", "within_only", "either", "combined")
            ),
            "Crossings",
        )
    rank = {(r["node"], r["model"]): r for r in read(folder / "rank/ranking.csv")}
    for node in ("all", *nodes):
        for pre in ("", "K_"):
            for a, b in (("base", "S"), ("R", "RS")):
                check(
                    all(
                        rank[node, pre + a][k] == rank[node, pre + b][k]
                        for k in ("video_auc", "event_auc")
                    ),
                    "Shift ranking",
                )
    for r in read(folder / "calibration.csv"):
        check(
            sum(int(r[k] or 0) for k in ("observed", "skip", "unknown", "wrong"))
            == int(r["n"]),
            "Calibration",
        )
    for r in read(folder / "diagnostics/coherence.csv"):
        if r["stage"] == "selected":
            ref = summaries[r["method"], r["node"]]
            check(
                r["n"] == ref["auto"]
                and r["direct"] == ref["direct"]
                and r["unknown"] == ref["unknown"],
                "Coherence",
            )
    for key, rows in public(folder).items():
        match(read(folder / "diagnostics" / (key + ".csv")), rows, key)
    joint = aggregate(curves, read(folder / "structure/certificates.csv"), video)
    match(read(folder / "structure/capacities.csv"), joint, "Joint bounds")
    for z in joint:
        m, node = z["model"], z["node"]
        check(z["nominal"] == int(summaries[m, node]["auto"]), "Initial capacity")
        if m != "RSI":
            arm = ("" if m == "base" else m) + "G"
            check(
                z["lower"] == int(summaries[arm, node]["auto"]), "Structural capacity"
            )
        if m == "RSP":
            check(
                z["fixed_matching"] == int(summaries["RSPH", node]["auto"]), "Witness"
            )
    print("25L OK: 18 decisions x 24 videos, 90 summaries, 36 joint capacity problems")
    print(
        "Historical controls, quotas, costs, rates, transitions, contrasts and sensitivity verified."
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, default=DEST)
    audit(p.parse_args().report)
