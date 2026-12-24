"""Development-only post hoc frontier using the 25I integer algorithm."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import LIMIT, check, layers, read, write_new
from joint25 import Graph, combine, feasible

COMMON = ("stack_base", "stack_CRT", "scene_RT")
DEST = Path(__file__).resolve().parent / "results/motion25"


def tables(root, evidence, pred):
    from capacity import capacity, profile
    from motion25_eval import PAIR, development, load_scores, price

    scores, methods = load_scores(pred / "scores.csv")
    data, v = development(root, evidence)
    check(scores[PAIR].equals(v[PAIR]), "Misaligned")
    stats = []
    records = []
    for node, (t, _) in data.items():
        for s in t["roster"].seq:
            d = scores[scores.seq == s]
            edges = list(zip(d.old, d.new, strict=True))
            bad = dict(
                zip(edges, (~v.loc[d.index, "strict_ok"]).astype(int), strict=True)
            )
            graphs = {
                m: layers(dict(zip(edges, map(price, d[m]), strict=True)))["frozen"]
                for m in methods
            }
            shared = set.intersection(*(set(graphs[m]) for m in COMMON))
            for stage, group in [("own", methods), ("common", COMMON)]:
                for m in group:
                    weights = (
                        graphs[m]
                        if stage == "own"
                        else {e: graphs[m][e] for e in sorted(shared)}
                    )
                    g = Graph(weights, bad)
                    tab = g.tables(g.nu)[0]
                    theoretical = capacity(profile(weights))
                    check(
                        theoretical
                        == max(k for (k, _), a in tab.items() if a.edits == 0),
                        "Capacity",
                    )
                    info = {"stage": stage, "method": m, "node": node, "seq": s}
                    stats.append(
                        dict(
                            **info,
                            edges=len(weights),
                            max_matching=g.nu,
                            forecast=theoretical,
                        )
                    )
                    for (k, f), choice in sorted(tab.items()):
                        records.append(
                            dict(
                                **info,
                                volume=k,
                                failed=f,
                                edits=choice.edits,
                                kept_cost=choice.cost,
                            )
                        )
    return {"graphs": stats, "profiles": records}


def public(folder):
    stats = read(folder / "graphs.csv")
    records = read(folder / "profiles.csv")
    tab = defaultdict(dict)
    for r in records:
        h = tab[r["stage"], r["method"], r["seq"]]
        k, f, d, w = map(int, (r["volume"], r["failed"], r["edits"], r["kept_cost"]))
        check(
            (k, f) not in h and 0 <= f <= k and 0 <= d <= k and 0 <= w <= k * LIMIT,
            "Local profile",
        )
        h[k, f] = d
    ref = {(r["method"], r["seq"]): r for r in read(folder / "video.csv")}
    groups = defaultdict(list)
    for r in stats:
        stage, m, s = r["stage"], r["method"], r["seq"]
        z = ref[m, s]
        h = tab[stage, m, s]
        check(
            h[0, 0] == 0
            and max(k for k, f in h) == int(r["max_matching"])
            and int(r["forecast"]) == max(k for (k, f), d in h.items() if not d),
            "Local end",
        )
        if stage == "own":
            check(
                r["forecast"] == z["auto"] and r["edges"] == z["frozen"],
                "Decision capacity",
            )
        for node in ("all", r["node"]):
            groups[stage, m, node].append((h, r, z))
    out = []
    for (stage, m, node), group in sorted(groups.items()):
        upper = sum(int(r["max_matching"]) for _, r, _ in group)
        fixed = sum(int(z["fixed"]) for _, _, z in group)
        manual = sum(int(z["events"]) for _, _, z in group) - fixed
        acc = feasible(combine([h for h, _, _ in group], upper // 10))
        for pct in (0, 5, 10):
            target = fixed + max(1, (manual * pct + 99) // 100)
            val = acc.get(target)
            higher = min(
                ((a[0], k) for k, a in acc.items() if k >= target), default=None
            )
            out.append(
                {
                    "stage": stage,
                    "method": m,
                    "node": node,
                    "pct": pct,
                    "target": target,
                    "edges": sum(int(r["edges"]) for _, r, _ in group),
                    "max_matching": upper,
                    "forecast": sum(int(r["forecast"]) for _, r, _ in group),
                    "no_edit_joint": max(
                        (k for k, a in acc.items() if a[0] == 0), default=0
                    ),
                    "ideal_joint": max(acc, default=0),
                    "exact_edits": val[0] if val else "",
                    "exact_failed": val[1] if val else "",
                    "at_least_edits": higher[0] if higher else "",
                    "attained_at": higher[1] if higher else "",
                }
            )
    check(len(out) == 26 * 5 * 3 and len(stats) == 26 * 24, "Missing cases")
    return {"goals": out}


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "evidence", "pred", "out", "analysis"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    from shutil import copyfile

    write_new(args.out, tables(args.root, args.evidence, args.pred))
    for name in ("video", "summary", "changes", "volume", "geometry", "registration"):
        copyfile(args.analysis / (name + ".csv"), args.out / (name + ".csv"))
    write_new(args.out / "joint", public(args.out))
