"""25J. Public aggregate checks without private images, references, or ML libraries."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import RESULTS, check, read, write_new
from joint25 import combine, feasible
from motion25_joint import DEST, public

OLD = RESULTS / "netcost" / "analysis"


def by(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    return groups


def shifts(curves):
    out = []
    for node, rows in [("all", curves), *by(curves, "node").items()]:
        fixed = forced = 0
        tables = []
        for group in by(rows, "seq").values():
            q = int(group[0]["fixed"])
            levels = [int(r["mandatory"]) for r in group]
            check(
                [int(r["volume"]) for r in group] == list(range(len(levels)))
                and levels[0] == 0
                and levels == sorted(levels)
                and q < len(levels),
                "Curve",
            )
            forced += levels[q]
            fixed += q
            tables.append({(k, f): max(q - k, 0) for k, f in enumerate(levels)})
        target = fixed + 1
        acc = feasible(combine(tables, target // 10))
        check(target in acc, "No relaxed witness")
        dropped, fail, _ = acc[target]
        out.append(
            {
                "node": node,
                "fixed": fixed,
                "forced_at_fixed": forced,
                "target": target,
                "allow": target // 10,
                "min_dropped": dropped,
                "additions": target - fixed + dropped,
                "witness_failed": fail,
            }
        )
    return {"redistribution": out}


def controls():
    for name, n in [
        ("summary", 23),
        ("automatic", 41),
        ("allocation", None),
        ("previous", None),
    ]:
        d = by(read(OLD / (name + ".csv")), "node")
        for i in range(19, 23):
            g = d[str(i)]
            if n:
                check(len(g) == n == len(by(g, "method")), "Incomplete controls")
            elif name == "previous":
                check(len(by(g, "method")) == 10, "Missing ablation")
            else:
                check(len(g) == (15 if i == 19 else 18), "Scheduling")
    old = by(read(OLD / "summary.csv"), "node")["all"]
    result = {
        r["method"]: (int(r["auto"]), int(r["auto"]) - int(r["correct"])) for r in old
    }
    check(
        {m: result[m] for m in ("count", "fixed2", "net", "score")}
        == {"count": (86, 6), "net": (86, 7), "fixed2": (264, 80), "score": (384, 112)},
        "Wrong comparison",
    )
    return {r["seq"]: r for r in read(OLD / "by_video.csv") if r["method"] == "count"}


def sensitivity(video, old):
    # Delete completed prediction blocks, without training new models.
    out = []
    for m, rows in sorted(by(video, "method").items()):
        for level in ("seq", "node"):
            for omit in sorted(by(rows, level)):
                left = [r for r in rows if r[level] != omit]
                n = sum(int(r["auto"]) for r in left)
                f = sum(int(r["failed"]) for r in left)
                base = sum(int(old[r["seq"]]["auto"]) for r in left)
                fixed = sum(int(r["fixed"]) for r in left)
                out.append(
                    {
                        "method": m,
                        "level": level,
                        "omit": omit,
                        "auto": n,
                        "failed": f,
                        "vs_count": n - base,
                        "vs_fixed": n - fixed,
                        "risk_pass": bool(n and f * 10 <= n),
                        "joint_pass": bool(n > fixed and f * 10 <= n),
                    }
                )
    return {"omission": out}


def accounting(folder):
    old = controls()
    videos = read(folder / "video.csv")
    reg = read(folder / "registration.csv")
    check(len(reg) == len(old) == 24 and {r["seq"] for r in reg} == set(old), "Roster")
    check(
        [
            sum(int(r[k]) for r in reg)
            for k in ("frames", "transitions", "registered", "eligible", "compensated")
        ]
        == [7463, 7439, 7327, 5510, 4799],
        "Evidence",
    )
    summary = {(r["method"], r["node"]): r for r in read(folder / "summary.csv")}
    check(len(summary) == 115 and len(videos) == 552, "Missing outcomes")
    geometry = {r["label"]: r for r in read(folder / "geometry.csv")}
    for key in ("n", "stable", "better", "worse"):
        check(
            sum(int(r[key]) for k, r in geometry.items() if k != "all")
            == int(geometry["all"][key]),
            "Geometry totals",
        )
    for r in read(folder / "mechanism/separation.csv"):
        if r["seq"] == "all":
            k = r["against"]
            n = int(geometry[k]["stable"])
            check(
                int(r["pos"]) == int(geometry["direct"]["stable"])
                and int(r["neg"]) == n - (int(r["pos"]) if k == "all" else 0),
                "AUC populations",
            )
        check(all(0 <= float(r[c]) <= 1 for c in ("raw", "compensated")), "AUC")
    strata = read(folder / "mechanism/strata.csv")
    for group in by(strata, "feature").values():
        for q in by(group, "method").values():
            check(
                [sum(int(a[s]) for a in q) for s in ("n", "direct", "unknown")]
                == [5510, 561, 2090],
                "Strata",
            )
    for r in videos:
        m, n = r["method"], int(r["auto"])
        f = int(r["failed"])
        check(
            n + int(r["manual"]) == int(r["events"])
            and n - f == int(r["correct"]) == int(r["direct"]) + int(r["skip"])
            and f == sum(int(r[k]) for k in ("unknown", "wrong", "returns")),
            "Denominator",
        )
        if n:
            check(
                float(r["predicted_loss"]) <= 0.1
                and abs(float(r["risk"]) - f / n) < 1e-10,
                "Risk",
            )
        else:
            check(not r["risk"] and not r["predicted_loss"], "Empty prediction")
    for m, group in by(videos, "method").items():
        check(len(group) == 24 and set(by(group, "seq")) == set(old), "Coverage")
        for node, g in [("all", group), *by(group, "node").items()]:
            ref = summary[m, node]
            for field in (
                "events",
                "fixed",
                "eligible",
                "frozen",
                "manual",
                "auto",
                "correct",
                "failed",
                "unknown",
                "wrong",
                "returns",
                "direct",
                "skip",
                "active",
                "over",
                "vs_fixed",
            ):
                check(int(ref[field]) == sum(int(r[field]) for r in g), field)
            n, f = int(ref["auto"]), int(ref["failed"])
            check(
                (not n and not ref["risk"])
                or (n and abs(float(ref["risk"]) - f / n) < 1e-10),
                "Combined risk",
            )
            check(
                int(ref["largest"]) == max(int(r["auto"]) for r in g), "Largest scene"
            )
            check(
                ref["passes"] == str(n > int(ref["fixed"]) and 10 * f <= n),
                "Joint outcome",
            )
    for r in read(folder / "changes.csv"):
        ref = summary[r["method"], r["node"]]
        base = summary["stack_base", r["node"]]
        for field in ("auto", "direct", "failed"):
            ext = {"auto": "", "direct": "_direct", "failed": "_bad"}[field]
            check(
                int(ref[field]) - int(base[field])
                == int(r["added" + ext]) - int(r["lost" + ext]),
                "Swap",
            )
    volumes = read(folder / "volume.csv")
    for group in by(volumes, "method").values():
        for rows in by(group, "reference").values():
            pooled, *parts = rows
            check(pooled["node"] == "all" and len(parts) == 4, "Equal volumes")
            for field in (
                "auto",
                "failed",
                "correct",
                "wrong",
                "unknown",
                "returns",
                "skip",
                "direct",
            ):
                check(
                    int(pooled[field]) == sum(int(r[field]) for r in parts),
                    "Volume sums",
                )
    check(
        len(volumes) == 230
        and all(r["shortfall"] == "0" and r["requested"] == r["auto"] for r in volumes),
        "Volume",
    )
    goals = public(folder)["goals"]
    check(
        [{k: str(v) for k, v in r.items()} for r in goals]
        == read(folder / "joint/goals.csv"),
        "25I goals",
    )
    return {**shifts(read(folder / "quota/curves.csv")), **sensitivity(videos, old)}


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--folder", type=Path, default=DEST)
    p.add_argument("--emit", action="store_true")
    args = p.parse_args()
    extra = accounting(args.folder)
    if args.emit:
        write_new(args.folder / "diagnostics", extra)
    else:
        for name, rows in extra.items():
            check(
                [{k: str(v) for k, v in r.items()} for r in rows]
                == read(args.folder / "diagnostics" / (name + ".csv")),
                name,
            )
    print("25J aggregate checks passed")
