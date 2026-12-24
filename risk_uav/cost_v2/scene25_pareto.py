"""25K. Exact quota loss vs price repair frontier at unchanged total volume."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import check, read, write_new


def solve(cap, profiles, max_move, max_edit):
    limit = sum(cap.values()) // 10
    best = {(0, 0, 0): 0}
    for s, n in cap.items():
        after = {}
        options = [
            (max(0, n - k), max(0, k - n), e, f)
            for (k, f), e in profiles[s].items()
            if abs(k - n) <= max_move and e <= max_edit and f <= limit
        ]
        for (lost, added, edits), bad in best.items():
            for a, b, d, f in options:
                z = lost + a, added + b, edits + d
                if max(z[:2]) <= max_move and z[2] <= max_edit and bad + f <= limit:
                    after[z] = min(after.get(z, limit + 1), bad + f)
        best = after
    frontier = []
    prior = max_edit + 1
    for k in range(max_move + 1):
        val = min(
            ((d, f) for (a, b, d), f in best.items() if a == b == k), default=None
        )
        if val and val[0] < prior:
            prior = val[0]
            frontier.append(
                {
                    "volume": sum(cap.values()),
                    "dropped": k,
                    "added": k,
                    "edits": prior,
                    "failed": val[1],
                }
            )
    return frontier


def public(folder):
    cap = {
        r["seq"]: int(r["auto"])
        for r in read(folder / "video.csv")
        if r["method"] == "ESAM"
    }
    extremes = {
        r["first"]: r
        for r in read(folder / "diagnostics/shifts.csv")
        if r["graph"] == "frozen" and r["node"] == "all" and r["initial"] == r["target"]
    }
    profiles = defaultdict(dict)
    for r in read(folder / "joint/profiles.csv"):
        if r["method"] == "ESAM":
            profiles[r["seq"]][int(r["volume"]), int(r["failed"])] = int(r["edits"])
    rows = solve(
        cap, profiles, int(extremes["edit"]["dropped"]), int(extremes["drop"]["edits"])
    )
    for first, idx in [("edit", -1), ("drop", 0)]:
        check(
            all(
                int(extremes[first][k]) == rows[idx][k]
                for k in ("dropped", "edits", "failed")
            ),
            "Bad endpoint",
        )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    write_new(a.report / "pareto", {"frontier": public(a.report)})
