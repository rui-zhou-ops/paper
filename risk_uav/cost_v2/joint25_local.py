"""Node 25I local-only verification. Reads only locked, previously revealed text."""

import argparse
from collections import defaultdict
from pathlib import Path
from bisect import bisect_right

from capacity import (
    LIMIT,
    NAMES,
    PUBLIC,
    RESULTS,
    check,
    layers,
    profile,
    read,
    write_new,
)
from capacity_build import graphs, endpoint_labels
from joint25 import Graph, bitset, Option, shrink, combine, feasible, fixed_batch

DEST = RESULTS / "joint25"


def data(base, node):
    from reliability_source import Checked

    root = base / f"node{node}"
    public = RESULTS / NAMES[node]
    roster, cost, _ = graphs(root, public)
    stats = {
        (r["seq"], r["stage"]): r
        for r in read(PUBLIC / "profiles/graphs.csv")
        if int(r["node"]) == node
    }
    videos = {s: r.frames for s, r in roster.items()}
    with Checked(root, manifest_path=public / "members.csv", videos=videos) as reader:
        for s, r in sorted(roster.items()):
            good, direct = endpoint_labels(root, r, reader, cost[s])
            graph = layers(cost[s])
            for name, w in graph.items():
                row = stats[s, name]
                check(
                    (len(w), sum(good[e] for e in w), sum(direct[e] for e in w))
                    == tuple(
                        int(row[key]) for key in ("edges", "good_edges", "direct_edges")
                    ),
                    "Archived graph mismatch",
                )
            yield s, graph, {e: int(not good[e]) for e in good}


def split_bound(w, bad, minimum, cap):
    # Drop conflicts BETWEEN colors of the retained matching. Respect t, min failures and prices.
    p, n = [profile({e: x for e, x in w.items() if bad[e] == i}) for i in (0, 1)]
    out = {}
    for t, f in enumerate(minimum):
        if f > cap:
            continue
        for b in range(min(cap, t, len(n) - 1) + 1):
            if n[b] > t * LIMIT:
                break
            a = min(t - b, bisect_right(p, t * LIMIT - n[b]) - 1)
            k = t, max(b, f)
            v = Option(t - a - b, p[a] + n[b], 0, 0)
            if k not in out or v < out[k]:
                out[k] = v
    return shrink(out)


def scalar(tab):
    return {key: opt.edits for key, opt in tab.items()}


def inspect(base, node):
    contents = list(data(base, node))
    names = [s for s, _, _ in contents]
    gs = [Graph(graph["frozen"], bad) for s, graph, bad in contents]
    cap = sum(g.nu for g in gs) // 10
    exact, relax = map(list, zip(*(g.tables(cap) for g in gs)))
    minima = defaultdict(list)
    for r in read(PUBLIC / "profiles/curves.csv"):
        if int(r["node"]) == node and r["stage"] == "eligible":
            check(int(r["k"]) == len(minima[r["seq"]]), "Missing volume")
            minima[r["seq"]].append(int(r["strict_min"]))
    cap_e = sum(len(v) - 1 for v in minima.values()) // 10
    broad = [
        split_bound(graph["eligible"], bad, minima[s], cap_e)
        for s, graph, bad in contents
    ]
    return names, gs, dict(joint=exact, relaxed=relax, eligible_lb=broad), contents


def original(graph, row):
    # The old table stored per-video counts and loss, not a unique edge list.
    q = int(row["unchanged"])
    opts = []
    for m in graph.packs:
        a = sorted(bitset(m), key=lambda i: (graph.w[i], graph.f[i], i))[:q]
        if len(a) == q:
            mask = sum(1 << i for i in a)
            opts.append((sum(graph.w[i] for i in a), graph.failures(mask), mask))
    w, _, mask = min(opts)
    check(w == int(row["unchanged_loss_ticks"]), "Original F(q)")
    return mask


def complete(g, w, bad, t, d):
    """Constructive upper bound on eligible graph. Optional search, not a new gate."""
    q = t - d
    seen = set()
    for m in g.packs:
        order = sorted(bitset(m), key=lambda i: (g.w[i], i))
        groups = [[i for i in order if g.f[i] == s] for s in (0, 1)]
        for b in range(min(len(groups[1]), q) + 1):
            ids = groups[0][: q - b] + groups[1][:b]
            cost = sum(g.w[i] for i in ids)
            if len(ids) != q or cost > t * LIMIT:
                continue
            mask = sum(1 << i for i in ids)
            if mask in seen:
                continue
            seen.add(mask)
            a = {g.edges[i][0] for i in ids}
            c = {g.edges[i][1] for i in ids}
            check(len(a) == len(c) == q and g.failures(mask) == b, "Bad retention")
            residual = {e: bad[e] for e in w if e[0] not in a and e[1] not in c}
            curve = profile(residual) if d else [0]
            if d < len(curve):
                yield (b + curve[d], cost, b, curve[d])


def build(base):
    from joint25_tree import tree_check

    results = defaultdict(list)
    for node in (24, 25):
        names, gs, tabs, raw = inspect(base, node)
        old = {
            r["seq"]: r
            for r in read(PUBLIC / "distance/extension.csv")
            if int(r["node"]) == node and r["stage"] == "frozen"
        }
        targets = [int(old[s]["requested"]) for s in names]
        saved = [original(g, old[s]) for g, s in zip(gs, names)]
        cap = sum(g.nu for g in gs) // 10
        for i, (g, s) in enumerate(zip(gs, names)):
            x, y = tabs["joint"][i], tabs["relaxed"][i]
            cells = tree_check(g, cap, x, y)
            results["graphs"].append(
                dict(
                    node=node,
                    seq=s,
                    edges=len(g.edges),
                    leaf_edges=g.leaves.bit_count(),
                    maximal=len(g.packs),
                    max_size=g.nu,
                    tree_states=cells,
                    local_equal=int(scalar(x) == scalar(y)),
                )
            )
        fronts = {}
        for method, tables in tabs.items():
            budgets = sum(max(k for k, j in v) for v in tables) // 10
            fronts[method] = feasible(combine([scalar(t) for t in tables], budgets))
            for s, tab in zip(names, tables):
                for (t, j), v in sorted(tab.items()):
                    results["local"].append(
                        dict(node=node, method=method, seq=s, t=t, j=j, d=v.edits)
                    )
        goals = [
            r
            for r in read(RESULTS / "transfer25/targets.csv")
            if int(r["node"]) == node
        ]
        for r in goals:
            total = int(r["auto"])
            for method in ("joint", "eligible_lb"):
                count, quota, path = fronts[method][total]
                rows = []
                for s, g, (_, graph, bad), tab, key in zip(
                    names, gs, raw, tabs[method], path, strict=True
                ):
                    t, j = key
                    v = tab[key]
                    if method == "joint":
                        g.verify(t, j, v)
                        b = g.failures(v.kept)
                        f, price, c = j, v.cost, j - b
                    else:
                        # The relaxation is exact only when a full certificate closes it.
                        f, price, b, c = min(
                            complete(g, graph["eligible"], bad, t, v.edits)
                        )
                    rows.append(
                        dict(
                            node=node,
                            target=total,
                            stage="frozen" if method == "joint" else "eligible",
                            seq=s,
                            t=t,
                            lower_j=j,
                            d=v.edits,
                            kept_fail=b,
                            fill_fail=c,
                            fail=f,
                            kept_loss_ticks=price,
                            budget_ticks=t * LIMIT,
                        )
                    )
                check(
                    10 * sum(x["fail"] for x in rows) <= total
                    and sum(x["d"] for x in rows) == count,
                    "Gap remains",
                )
                results["witness"].extend(rows)
            _, _, path = fronts["relaxed"][total]
            masks = [tab[p].kept for tab, p in zip(tabs["relaxed"], path)]
            cases = [("relaxed", [p[0] for p in path], masks)]
            if total == sum(targets):
                cases.append(("old_counts", targets, saved))
            for kind, volumes, kept in cases:
                states, scores = fixed_batch(gs, volumes, kept)
                check(scores is not None, "Nonleaf in reported repair")
                m, h, z = scores
                for i, (g, t, mask) in enumerate(zip(gs, volumes, kept)):
                    sub = g.fixed(t, mask)
                    # Minimum omissions in a fixed video at an exact failure count.
                    for b, d in sorted(sub.items()):
                        results["retention"].append(
                            dict(
                                node=node,
                                target=total,
                                kind=kind,
                                seq=names[i],
                                t=t,
                                kept=mask.bit_count(),
                                kept_fail=g.failures(mask),
                                fail=b,
                                omit=d,
                            )
                        )
                results["repair"].append(
                    dict(
                        node=node,
                        target=total,
                        kind=kind,
                        quota=total // 10,
                        initial_edits=total - sum(r.bit_count() for r in kept),
                        retained_fail=sum(g.failures(r) for g, r in zip(gs, kept)),
                        m=m,
                        h=h,
                        z=z,
                        omit=min(d for b, d in states.items() if b <= total // 10),
                    )
                )
    return results


if __name__ == "__main__":
    from joint25_audit import checked, derive

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        type=Path,
        required=True,
        help="Parent of archived node24 and node25 text",
    )
    parser.add_argument(
        "--new", type=Path, help="Write only into a new directory. Default compares."
    )
    args = parser.parse_args()
    if args.new is not None:
        check(not args.new.exists(), "Already exists")
    inputs = build(args.base)
    tables = {**inputs, **derive(inputs)}
    if args.new is None:
        checked(DEST, tables)
    else:
        write_new(args.new, tables)
    print({k: len(v) for k, v in tables.items()})
    for row in tables["comparison"]:
        print(row)
