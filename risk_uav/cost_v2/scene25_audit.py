"""Recompute 25K allocation, edit trade-offs and diagnostics with Python 3.12+ only."""

from argparse import ArgumentParser
from math import isclose
from pathlib import Path

from capacity import RESULTS, UNIT, check, read
from motion25_audit import controls
from scene25_allocate import allocate
from scene25_diagnose import J, run
from scene25_joint import goals
from scene25_pareto import public
from scene25_plot import figure

DEST = RESULTS / "scene25"
FIELDS = [
    "events",
    "fixed",
    "eligible",
    "frozen",
    "manual",
    "vs_fixed",
    "auto",
    "correct",
    "failed",
    "unknown",
    "wrong",
    "returns",
    "skip",
    "direct",
]


def compare(folder, name, computed):
    rows = read(folder / (name + ".csv"))
    check(
        rows == [{k: str(x) for k, x in r.items()} for r in computed],
        "Mismatch: " + name,
    )


def strict(r):
    n, g, f, u, w, b, k, d = [
        int(r[j])
        for j in [
            "auto",
            "correct",
            "failed",
            "unknown",
            "wrong",
            "returns",
            "skip",
            "direct",
        ]
    ]
    check(
        min(n, g, f, u, w, b, k, d) >= 0
        and n == g + f
        and f == u + w + b
        and g == k + d,
        "Outcomes",
    )
    check(
        isclose(f / n, float(r["risk"]), abs_tol=1e-10) if n else not r["risk"],
        "Undefined risk",
    )


def totals(r):
    strict(r)
    n, f, x = [int(r[j]) for j in ("auto", "failed", "fixed")]
    check(
        n <= int(r["frozen"]) <= int(r["eligible"])
        and int(r["events"]) == int(r["manual"]) + n
        and n - x == int(r["vs_fixed"])
        and str(n > x and 10 * f <= n) == r["passes"],
        "Rule",
    )
    check(
        (0 <= float(r["predicted_loss"]) <= 0.100000000001)
        if n
        else not r["predicted_loss"],
        "Budget",
    )


def audit(folder):
    old = controls()
    hist = read(J / "summary.csv")
    check(
        len(hist) == 115 and len({r["method"] for r in hist}) == 23,
        "Missing 25J comparison",
    )
    for m, n, f in [("scene_RT", 101, 8), ("stack_CRT", 75, 12)]:
        a = [r for r in hist if r["method"] == m and r["node"] == "all"]
        check(
            len(a) == 1 and (int(a[0]["auto"]), int(a[0]["failed"])) == (n, f),
            "Historical change",
        )
    video = read(folder / "video.csv")
    summary = read(folder / "summary.csv")
    arms = {r["method"] for r in video}
    check(
        len(arms) == 17 and len(video) == 408 and len(summary) == 85 and len(old) == 24,
        "Coverage",
    )
    check(len({(r["method"], r["node"]) for r in summary}) == 85, "Duplicates")
    index = {}
    for r in video:
        totals(r)
        index[r["method"], r["seq"]] = r
    for m in arms:
        check({s for k, s in index if k == m} == set(old), "Roster")
    for r in summary:
        totals(r)
        u = [
            z
            for z in video
            if z["method"] == r["method"] and r["node"] in ("all", z["node"])
        ]
        check(
            all(sum(int(z[j]) for z in u) == int(r[j]) for j in FIELDS),
            "Misaggregation",
        )
        check(
            sum(int(z["active"]) for z in u) == int(r["active"])
            and max(int(z["auto"]) for z in u) == int(r["largest"]),
            "Concentration",
        )
        if r["node"] == "all":
            check(
                (int(r["fixed"]), int(r["events"]), int(r["eligible"]))
                == (264, 2181, 5510),
                "Denominator",
            )
    for r in read(folder / "volume.csv"):
        strict(r)
        check(int(r["auto"]) + int(r["shortfall"]) == int(r["requested"]), "Ranking")
    for r in read(folder / "causes.csv"):
        check(
            int(r["unknown"])
            == sum(int(r[k]) for k in ["old_only", "new_only", "both"])
            and int(r["wrong"]) + int(r["unknown"]) == int(r["failed"]),
            "Attribution",
        )
    for r in read(folder / "endpoints.csv"):
        check(
            sum(
                int(r[k])
                for k in ["ok", "mixed", "assignment", "below50", "sparse", "disjoint"]
            )
            == int(r["n"]),
            "Endpoint partition",
        )
    for r in read(folder / "calibration.csv"):
        check(
            sum(int(r[k] or 0) for k in ["observed", "skip", "wrong", "unknown"])
            == int(r["n"]),
            "Calibration",
        )
    check(
        len(read(folder / "calibration.csv")) == 19 * 5 * 3
        and len(read(folder / "volume.csv")) == 170,
        "Coverage",
    )
    for r in read(folder / "scenes.csv"):
        check(
            int(r["n"]) == int(r["direct"]) + int(r["skip"]) + int(r["failed"]),
            "Scene total",
        )
    compare(folder, "joint/goals", goals(video, read(folder / "joint/profiles.csv")))
    for name, data in run(folder).items():
        compare(folder, "diagnostics/" + name, data)
    compare(folder, "pareto/frontier", public(folder))
    output = allocate(read(folder / "frontier.csv"), video)
    for name, data in output.items():
        compare(folder, "stress/" + name, data)
    outcomes = read(folder / "stress/observed.csv")
    check(len(outcomes) == 510, "Stress rows")
    seen = set()
    lookup = {
        (r["method"], r["node"], r["pp"]): r for r in read(folder / "stress/stress.csv")
    }
    for r in outcomes:
        strict(r)
        key = r["method"], r["node"], r["pp"]
        row = lookup[key]
        seen.add((*key, r["rule"]))
        n = int(r["auto"])
        cost = int(row["cost" if r["rule"] == "minimax" else "same_volume_cost"])
        check(
            n == int(row["volume"])
            and (
                not n
                or isclose(float(r["predicted_loss"]), cost / (UNIT * n), abs_tol=1e-10)
            ),
            "Allocation cost",
        )
        if r["pp"] == "0":
            ref = next(a for a in summary if (a["method"], a["node"]) == key[:2])
            check(all(r[k] == ref[k] for k in FIELDS[6:]), "Nominal mismatch")
    check(len(seen) == 510, "Stress keys")
    check(
        (folder / "decisions.svg").read_text(encoding="utf-8") == figure(folder),
        "Decision figure",
    )
    print(
        "25K OK | 17 arms, 24 videos, 85 summaries, 255 allocation problems, 510 decisions"
    )
    print(
        "Recomputed profiles-to-goals, Pareto trade-offs, contrasts, sensitivity and stress quotas."
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, default=DEST)
    audit(p.parse_args().report)
