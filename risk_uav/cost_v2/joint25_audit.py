"""Public replay of the 25I certificates using integer aggregate states only."""

import argparse
from collections import defaultdict
from pathlib import Path

from capacity import LIMIT, NAMES, PUBLIC, RESULTS, check, read
from joint25 import combine, feasible, repair

DEST = RESULTS / "joint25"
INPUTS = ("graphs", "local", "witness", "retention", "repair")
LABELS = {"seq", "method", "kind", "stage", "goal"}


def load(folder):
    return {
        name: [
            {k: v if k in LABELS else int(v) for k, v in row.items()}
            for row in read(folder / (name + ".csv"))
        ]
        for name in INPUTS
    }


def checked(folder, tables):
    for name, rows in tables.items():
        check(
            [{k: str(v) for k, v in r.items()} for r in rows]
            == read(folder / (name + ".csv")),
            name,
        )


def verify_repair(node, rows, rep, names, old):
    total = rep["target"]
    kind = rep["kind"]
    groups = defaultdict(dict)
    kept = {}
    vols = {}
    bad = {}
    for r in rows:
        if (r["target"], r["kind"]) != (total, kind):
            continue
        s = r["seq"]
        for tab, key in ((vols, "t"), (kept, "kept"), (bad, "kept_fail")):
            check(tab.setdefault(s, r[key]) == r[key], "Retention input")
        check(
            0 <= r["fail"] <= vols[s] and 0 <= r["omit"] <= kept[s] <= vols[s],
            "Retention range",
        )
        check(r["fail"] not in groups[s], "Repeated state")
        groups[s][r["fail"]] = r["omit"]
    check(
        sorted(groups) == names
        and sum(vols.values()) == total
        and total - sum(kept.values()) == rep["initial_edits"]
        and sum(bad.values()) == rep["retained_fail"]
        and rep["quota"] == total // 10,
        "Retention totals",
    )
    if kind == "old_counts":
        check(
            all(
                (vols[s], kept[s])
                == (int(old[s]["requested"]), int(old[s]["unchanged"]))
                for s in names
            ),
            "Original allocation",
        )
    # Regenerate every integer quota by an independent convolution of omission tables.
    dp = {0: 0}
    for s in names:
        nxt = {}
        for j, d in dp.items():
            for b, z in groups[s].items():
                nxt[j + b] = min(nxt.get(j + b, total + 1), d + z)
        dp = nxt
    m = min(dp)
    h = min(b for b, d in dp.items() if not d)
    z = min(b for b, d in dp.items() if b + d == h)
    check((m, h, z) == tuple(rep[k] for k in ("m", "h", "z")), "Endpoints")
    cut = None
    out = []
    for b in range(total + 1):
        if b in dp:
            cut = min(dp[b], cut if cut is not None else total + 1)
        check(cut == repair((m, h, z), b), "Omission formula")
        if b == total // 10:
            check(rep["omit"] == cut, "Repair at original risk")
        out.append(
            dict(
                node=node,
                target=total,
                kind=kind,
                quota=b,
                min_omit="" if cut is None else cut,
            )
        )
    return out


def derive(tables):
    result = defaultdict(list)
    for node in (24, 25):
        raw = {k: [r for r in v if r["node"] == node] for k, v in tables.items()}
        hist = next(
            r for r in read(PUBLIC / "analysis/history.csv") if int(r["node"]) == node
        )
        target = int(hist["target"])
        baseline = target - 1
        check(baseline == int(hist["fixed2"]), "Baseline")
        official = read(RESULTS / NAMES[node] / "analysis/summary.csv")
        check(
            len(official) == 23
            and len(read(RESULTS / NAMES[node] / "legacy/automatic.csv")) == 41,
            "Controls",
        )
        for key in ("net", "count", "fixed2", "score"):
            row = next(r for r in official if r["method"] == key)
            check(
                int(row["auto"]) == int(hist[key])
                and sum(int(row[k]) for k in ("unknown", "wrong", "returns"))
                == int(hist[key + "_fail"]),
                "Unchanged counts",
            )
        old = {
            r["seq"]: r
            for r in read(PUBLIC / "distance/extension.csv")
            if int(r["node"]) == node and r["stage"] == "frozen"
        }
        names = sorted(old)
        check(sorted(r["seq"] for r in raw["graphs"]) == names, "Videos")
        loc = defaultdict(lambda: defaultdict(dict))
        for row in raw["local"]:
            t, j, d = row["t"], row["j"], row["d"]
            group = loc[row["method"]][row["seq"]]
            check(0 <= j <= t and 0 <= d <= t and (t, j) not in group, "Local state")
            group[t, j] = d
        fronts = {}
        for method, groups in loc.items():
            check(
                sorted(groups) == names and all(g[0, 0] == 0 for g in groups.values()),
                "Missing local data",
            )
            cap = sum(max(k for k, j in g) for g in groups.values()) // 10
            fronts[method] = feasible(combine([groups[s] for s in names], cap))
        joint = fronts["joint"]
        relax = fronts["relaxed"]
        lb = fronts["eligible_lb"]
        check(joint.keys() <= relax.keys() and joint.keys() <= lb.keys(), "Feasibility")
        for s in names:
            row = next(r for r in raw["graphs"] if r["seq"] == s)
            check(
                row["local_equal"] == int(loc["joint"][s] == loc["relaxed"][s]),
                "Local gap",
            )
        check(
            len(raw["repair"]) == 4 and len(raw["witness"]) == 6 * len(names),
            "Missing certificates",
        )
        original_max = max(k for k, v in joint.items() if v[0] == 0)
        cert = next(
            r
            for r in read(PUBLIC / "analysis/summary.csv")
            if int(r["node"]) == node and r["stage"] == "frozen"
        )
        check(
            original_max
            == max(
                int(r["k"])
                for r in read(PUBLIC / "analysis/joint.csv")
                if int(r["node"]) == node and int(r["possible"])
            )
            and max(joint) == int(cert["strict_pool_10"]),
            "A endpoints",
        )
        for t in sorted(joint):
            d, j, _ = joint[t]
            check(0 <= relax[t][0] <= d and lb[t][0] <= d, "Ordering")
            best, k = min((v[0], k) for k, v in joint.items() if k >= t)
            result["frontier"].append(
                dict(
                    node=node,
                    t=t,
                    quota=t // 10,
                    strict_relax=relax[t][0],
                    joint=d,
                    min_fail_at_optimum=j,
                    gap=d - relax[t][0],
                    at_least=best,
                    first_best=k,
                    eligible_lb=lb[t][0],
                )
            )
        goals = [
            r
            for r in read(RESULTS / "transfer25/targets.csv")
            if int(r["node"]) == node
        ]
        for g in goals:
            t = int(g["auto"])
            check(t - baseline == int(g["manual_saved"]), "Goal")
            for method, stage in (("joint", "frozen"), ("eligible_lb", "eligible")):
                d, j, path = fronts[method][t]
                certs = [
                    r
                    for r in raw["witness"]
                    if r["target"] == t and r["stage"] == stage
                ]
                check([r["seq"] for r in certs] == names, "Missing certificate")
                for r, p in zip(certs, path, strict=True):
                    a, x = p
                    check(
                        (r["t"], r["lower_j"], r["d"])
                        == (a, x, loc[method][r["seq"]][p]),
                        "Check certificate against lower bound",
                    )
                    check(
                        0 <= r["kept_loss_ticks"] <= r["budget_ticks"] == a * LIMIT,
                        "Prediction",
                    )
                    check(
                        0 <= r["kept_fail"] <= a - r["d"]
                        and 0 <= r["fill_fail"] <= r["d"]
                        and r["fail"] == r["kept_fail"] + r["fill_fail"],
                        "Strict",
                    )
                f = sum(r["fail"] for r in certs)
                check(
                    j <= f <= t // 10 and sum(r["d"] for r in certs) == d, "Aggregate"
                )
                best, k = min((v[0], k) for k, v in fronts[method].items() if k >= t)
                check(best == d, "Separate proof required for at least T")
                result["goals"].append(
                    dict(
                        node=node,
                        goal=g["goal"],
                        stage=stage,
                        volume=t,
                        quota=t // 10,
                        lower=d,
                        constructed=d,
                        at_least=best,
                        first_best=k,
                        kept=t - d,
                        fail_in_certificate=f,
                        strict_in_certificate=t - f,
                        manual_saved=t - baseline,
                    )
                )
        for r in raw["repair"]:
            result["quotas"].extend(
                verify_repair(node, raw["retention"], r, names, old)
            )
            if r["kind"] == "relaxed":
                check(r["initial_edits"] == relax[r["target"]][0], "Relaxed seed")
        rep = next(r for r in raw["repair"] if r["kind"] == "old_counts")
        # Constrain the old allocation of volume only, then constrain its per-video edit counts as well.
        small = [
            {
                (t, j): d
                for (t, j), d in loc["joint"][s].items()
                if t == int(old[s]["requested"])
            }
            for s in names
        ]
        fix = feasible(combine(small, target // 10))[target]
        same = sum(
            min(j for (t, j), d in tab.items() if d <= int(old[s]["changes"]))
            for tab, s in zip(small, names)
        )
        result["comparison"].append(
            dict(
                node=node,
                target=target,
                quota=target // 10,
                pred_only=rep["initial_edits"],
                original_min_cost_fail=rep["retained_fail"],
                omit=rep["omit"],
                restricted_edits=rep["initial_edits"] + rep["omit"],
                same_volume_and_edits_min_fail=same,
                same_video_volumes=fix[0],
                same_volume_fail=fix[1],
                joint=joint[target][0],
                joint_fail=joint[target][1],
            )
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, default=DEST)
    args = p.parse_args()
    tables = derive(load(args.folder))
    checked(args.folder, tables)
    print("Verified derived tables:", {k: len(v) for k, v in tables.items()})
    for r in tables["comparison"]:
        print(r)
