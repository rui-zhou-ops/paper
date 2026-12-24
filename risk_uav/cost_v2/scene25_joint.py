"""25K. Hindsight only. Compare strict floors in K graphs and J's eligible graphs."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import RESULTS, check, read, write_new
from joint25 import Graph, combine, feasible


def tables(cache, folder):
    import pandas as pd

    from motion25_eval import price
    from scene25_fit import ARMS, PAIR, cached

    picked = pd.read_csv(cache / "frozen.csv")
    scores = cached(cache / "pred", "scores")
    truth = cached(cache / "input", "edges")
    check(
        picked[PAIR].equals(scores[PAIR]) and picked.strict_ok.equals(truth.strict_ok),
        "Misaligned",
    )
    tab = []
    for r in read(folder / "video.csv"):
        m, s = r["method"], r["seq"]
        check(m in ARMS, "Unknown arm")
        x = picked[picked.seq.eq(s)]
        keys = list(zip(x.old, x.new, strict=True))
        w = dict(zip(keys, map(price, scores.loc[x.index, m]), strict=True))
        from capacity import layers

        weights = layers(w)["frozen"]
        check(
            set(weights) == {k for k, yes in zip(keys, x[m], strict=True) if yes},
            "Graph mismatch",
        )
        bad = dict(zip(keys, ~x.strict_ok, strict=True))
        g = Graph(weights, bad)
        for (t, f), a in sorted(g.tables(g.nu)[0].items()):
            tab.append(
                {"method": m, "seq": s, "volume": t, "failed": f, "edits": a.edits}
            )
    return tab


def goals(video, tab):
    # Local minimum errors at the largest feasible quantity and after ideal edits.
    local = defaultdict(dict)
    for r in tab:
        t, f, d = [int(r[k]) for k in ("volume", "failed", "edits")]
        u = local[r["method"], r["seq"]]
        check((t, f) not in u and 0 <= f <= t and 0 <= d <= t, "Illegal profile")
        u[t, f] = d
    curve = {
        (r["seq"], int(r["volume"])): int(r["mandatory"])
        for r in read(RESULTS / "motion25/quota/curves.csv")
    }
    groups = defaultdict(list)
    for r in video:
        s = r["seq"]
        a = local[r["method"], s]
        c = int(r["auto"])
        check(
            a[0, 0] == 0 and max(t for (t, _), d in a.items() if d == 0) == c,
            "Wrong forecast",
        )
        # To keep the total at its maximum, every individual capacity is forced.
        strict = min(f for (t, f), d in a.items() if t == c and d == 0)
        ideal = min(f for t, f in a if t == c)
        check(curve[s, c] <= ideal <= strict <= int(r["failed"]), "Inconsistent floors")
        for node in ("all", r["node"]):
            groups[r["method"], node].append((r, a, curve[s, c], ideal, strict))
    out = []
    for (m, node), group in sorted(groups.items()):
        target = 1 + sum(int(r["fixed"]) for r, *_ in group)
        total = sum(int(r["auto"]) for r, *_ in group)
        mx = sum(max(t for t, _ in a) for _, a, *_ in group)
        acc = feasible(combine([a for _, a, *_ in group], mx // 10))
        better = min(
            ((d, k) for k, (d, *_) in acc.items() if k >= target), default=("", "")
        )
        out.append(
            {
                "method": m,
                "node": node,
                "forecast": total,
                "eligible_floor": sum(u[2] for u in group),
                "graph_floor": sum(u[3] for u in group),
                "budget_floor": sum(u[4] for u in group),
                "observed": sum(int(u[0]["failed"]) for u in group),
                "no_edit_joint": max(
                    (k for k, (d, *_) in acc.items() if not d), default=0
                ),
                "max_matching": mx,
                "ideal_joint": max(acc, default=0),
                "target": target,
                "exact_edits": acc.get(target, ("",))[0],
                "at_least_edits": better[0],
                "attained_at": better[1],
            }
        )
    return out


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    rows = tables(a.cache, a.report)
    write_new(
        a.report / "joint",
        {"profiles": rows, "goals": goals(read(a.report / "video.csv"), rows)},
    )
