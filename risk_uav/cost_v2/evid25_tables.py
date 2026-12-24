"""25N. Public factorial differences, influence and capacity summaries."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import RESULTS, read, write_new
from evid25_core import ARMS, MAIN, tag


def derive(path):
    out = defaultdict(list)
    tab = {(r["method"], r["node"]): r for r in read(path / "summary.csv")}
    quota = {
        (r["method"], r["node"]): r
        for r in read(path / "equal.csv")
        if r["quota"] == "fixed"
    }
    rank = {(r["method"], r["node"]): r for r in read(path / "ranking.csv")}
    nodes = ("19", "20", "21", "22")
    for node in ("all", *nodes):
        for key in "ERW":
            for a in ARMS[:8]:
                if key in a:
                    continue
                b = tag(a, key)
                row = {"node": node, "factor": key, "before": a, "after": b}
                for table, field, name in (
                    (tab, "auto", "auto"),
                    (tab, "failed", "failed"),
                    (tab, "direct", "direct"),
                    (tab, "risk", "risk"),
                    (quota, "failed", "failed264"),
                    (rank, "high_auc", "high_auc"),
                    (rank, "event_auc", "event_auc"),
                ):
                    u, v = (table[c, node][field] for c in (a, b))
                    row[name] = round(float(v) - float(u), 10) if u and v else ""
                out["factorial"].append(row)
    video = read(path / "video.csv")
    old = read(RESULTS / "netcost/analysis/by_video.csv")
    p = read(RESULTS / "nest25/video.csv")
    by = {r["seq"]: r["node"] for r in video}
    sets = {
        "count": [x for x in old if x["method"] == "count"],
        "P": [x for x in p if x["method"] == "P"],
    }
    for level, drop in [
        ("none", "all"),
        *(("node", n) for n in nodes),
        *(("seq", s) for s in sorted(by)),
    ]:
        use = {
            s
            for s, n in by.items()
            if (level == "none" or (n if level == "node" else s) != drop)
        }
        for a in ARMS:
            current = [x for x in video if x["method"] == a and x["seq"] in use]
            n, f, base = (
                sum(int(x[k]) for x in current) for k in ("auto", "failed", "fixed")
            )
            changes = {
                k: n - sum(int(x["auto"]) for x in z if x["seq"] in use)
                for k, z in sets.items()
            }
            out["influence"].append(
                {
                    "method": a,
                    "level": level,
                    "omitted": drop,
                    "auto": n,
                    "failed": f,
                    "risk": round(f / n, 10) if n else "",
                    "vs_fixed": n - base,
                    "vs_count": changes["count"],
                    "vs_P": changes["P"],
                    "passes": int(n > base and f * 10 <= n),
                }
            )
    for node in nodes:
        seq = [s for s, v in by.items() if v == node]
        target = int(tab[MAIN, node]["fixed"]) + 1
        menu = read(path / "menu/menu.csv")
        best = sum(
            max(int(x["hi"]) for x in menu if x["seq"] == s and x["menu"] != "edge")
            for s in seq
        )
        rel = [x for x in read(path / "posthoc/batch.csv") if x["node"] == node]
        credit = sum(
            int(x["ceiling"])
            for x in read(path / "credit/credit.csv")
            if x["node"] == node
        )
        upper = max(
            int(x["k"]) for x in rel if int(x["minimum_failed"]) <= int(x["allowed"])
        )
        ok = max(int(x["k"]) - int(x["minimum_failed"]) for x in rel)
        failed = sum(
            int(x["failed"])
            for x in read(path / "posthoc/extreme.csv")
            if x["node"] == node
        )
        out["limits"].append(
            {
                "node": node,
                "target": target,
                "required_ok": target - target // 10,
                "per_video": best,
                "per_edge": len(rel) - 1,
                "extreme_failed": failed,
                "min_failed_at_target": rel[target]["minimum_failed"],
                "max_ok": ok,
                "credit_ceiling": credit,
                "joint_upper": upper,
                "deficit": max(0, target - upper),
            }
        )
    return out


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    root = parser.parse_args().report
    write_new(root / "analysis", derive(root))
