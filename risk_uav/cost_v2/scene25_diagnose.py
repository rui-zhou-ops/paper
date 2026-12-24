"""25K. Post-selection diagnostics from aggregate tables only, standard library."""

from argparse import ArgumentParser
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import correlation, mean

from capacity import RESULTS, check, read, write_new
from joint25 import combine

J = RESULTS / "motion25"


def changes(vid, records):
    # Fixed K capacities are the reference quota vector. Moving one unit is a
    # decrease of one quota, even if several individual edges are replaced.
    tab = defaultdict(dict)
    for r in records:
        if r["method"] == "ESAM":
            tab[r["seq"]][int(r["volume"]), int(r["failed"])] = int(r["edits"])
    full = defaultdict(dict)
    for r in read(J / "quota/curves.csv"):
        full[r["seq"]][int(r["volume"]), int(r["mandatory"])] = 0
    out = []
    for node in ("all", "19", "20", "21", "22"):
        v = [r for r in vid if r["method"] == "ESAM" and node in ("all", r["node"])]
        cap = {r["seq"]: int(r["auto"]) for r in v}
        t = sum(cap.values())
        goal = 1 + sum(int(r["fixed"]) for r in v)
        for graph, profiles in [("all_eligible", full), ("frozen", tab)]:
            for priority in ["drop"] if graph == "all_eligible" else ["drop", "edit"]:
                upper = 1 + sum(max(k for k, _ in profiles[s]) for s in cap)

                def encode(drop, d, upper=upper, priority=priority):
                    return drop * upper + d if priority == "drop" else d * upper + drop

                tables = [
                    {
                        (k, f): encode(max(c - k, 0), d)
                        for (k, f), d in profiles[s].items()
                    }
                    for s, c in cap.items()
                ]
                # Encoded two-part costs can exceed the number selected.
                result = {}
                for (n, failures), (cost, plan) in combine(
                    tables, max(t, goal) // 10
                ).items():
                    z = cost, failures, plan
                    if n and 10 * failures <= n and (n not in result or z < result[n]):
                        result[n] = z
                for target in (t, goal):
                    record = {
                        "node": node,
                        "graph": graph,
                        "first": priority,
                        "initial": t,
                        "target": target,
                    }
                    if target not in result:
                        out.append(
                            dict(**record, dropped="", added="", edits="", failed="")
                        )
                        continue
                    value, f, path = result[target]
                    drop = sum(
                        max(c - k, 0)
                        for c, (k, _) in zip(cap.values(), path, strict=True)
                    )
                    d = sum(profiles[s][p] for s, p in zip(cap, path, strict=True))
                    check(
                        value == encode(drop, d) and sum(k for k, _ in path) == target,
                        "Invalid objective",
                    )
                    out.append(
                        dict(
                            **record,
                            dropped=drop,
                            added=target - t + drop,
                            edits=d if graph == "frozen" else "",
                            failed=f,
                        )
                    )
    return out


def factorial(summary):
    out = []
    for node in ("all", "19", "20", "21", "22"):
        lookup = {r["method"]: r for r in summary if r["node"] == node}
        for k in (1, 2):
            for keys in combinations("ESAM", k):
                diffs = defaultdict(list)
                for m in lookup:
                    if m == "equal_ESM" or set(keys) & set(m):
                        continue
                    for field in (
                        "auto",
                        "direct",
                        "unknown",
                        "wrong",
                        "skip",
                        "failed",
                    ):

                        def get(sub, m=m, lookup=lookup, field=field):
                            name = (
                                "".join(c for c in "ESAM" if c in sub or c in m)
                                or "base"
                            )
                            return int(lookup[name][field])

                        diffs[field].append(
                            sum(
                                (-1) ** (k - a) * get(sub)
                                for a in range(k + 1)
                                for sub in combinations(keys, a)
                            )
                        )
                check(len(diffs["auto"]) == 2 ** (4 - k), "Incomplete contrasts")
                out.append(
                    dict(
                        node=node,
                        term="".join(keys),
                        pairs=len(diffs["auto"]),
                        **{key: mean(x) for key, x in diffs.items()},
                        auto_up=sum(a > 0 for a in diffs["auto"]),
                        failed_up=sum(a > 0 for a in diffs["failed"]),
                    )
                )
    return out


def sensitivity(vid):
    rows = vid + read(J / "video.csv")
    size = {
        r["seq"]: int(r["auto"])
        for r in read(RESULTS / "netcost/analysis/by_video.csv")
        if r["method"] == "count"
    }
    out = []
    for m in [*sorted({r["method"] for r in vid}), "scene_RT", "stack_CRT"]:
        a = [r for r in rows if r["method"] == m]
        for group in ("seq", "node"):
            for held in sorted({r[group] for r in a}):
                remaining = [r for r in a if r[group] != held]
                n, f, fix = [
                    sum(int(r[key]) for r in remaining)
                    for key in ("auto", "failed", "fixed")
                ]
                count = sum(size[r["seq"]] for r in remaining)
                out.append(
                    {
                        "method": m,
                        "removed": group,
                        "key": held,
                        "auto": n,
                        "failed": f,
                        "fixed": fix,
                        "vs_count": n - count,
                        "strict": int(n > 0 and 10 * f <= n),
                        "joint": int(n > fix and 10 * f <= n),
                    }
                )
    return out


def heterogeneity(scenes):
    a = [r for r in scenes if int(r["n"])]
    out = []
    for signal in ("support", *[k for k in a[0] if k.startswith("s_")]):

        def rho(g, signal=signal):
            return correlation(
                [float(r[signal]) for r in g],
                [int(r["unknown"]) / int(r["n"]) for r in g],
                method="ranked",
            )

        for minimum in (1, 50):
            v = [r for r in a if int(r["n"]) >= minimum]
            vals = [rho([z for z in v if z["node"] != str(i)]) for i in range(19, 23)]
            out.append(
                {
                    "signal": signal,
                    "min_edges": minimum,
                    "n": len(v),
                    "rho": round(rho(v), 8),
                    "min_without_batch": round(min(vals), 8),
                    "max_without_batch": round(max(vals), 8),
                }
            )
    return out


def run(folder):
    vid = read(folder / "video.csv")
    return {
        "shifts": changes(vid, read(folder / "joint/profiles.csv")),
        "contrasts": factorial(read(folder / "summary.csv")),
        "sensitivity": sensitivity(vid),
        "heterogeneity": heterogeneity(read(folder / "scenes.csv")),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    write_new(a.report / "diagnostics", run(a.report))
