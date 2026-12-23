"""Separate identity equivalence from temporal succession and path quality."""

from collections import Counter, defaultdict
from itertools import combinations, pairwise

from strata import require, pd


def components(positive, negative, spans, edges):
    """Closure of explicitly positive answers. Produce proposals, never labels.

    All inputs are for a single video. No direct link skips a known member,
    even if that member cannot be connected in the original candidate graph.
    """
    links = defaultdict(set)
    for a, b in positive:
        links[a].add(b)
        links[b].add(a)
    visited = set()
    for root in sorted(links):
        if root in visited:
            continue
        block = set()
        stack = [root]
        while stack:
            node = stack.pop()
            if node not in block:
                block.add(node)
                stack.extend(links[node])
        visited.update(block)
        order = sorted(block, key=lambda k: (spans[k][0], k))
        if any(a in block and b in block for a, b in negative):
            yield order, [], "contradiction"
            continue
        if any(spans[a][1] >= spans[b][0] for a, b in pairwise(order)):
            yield order, [], "overlap"
            continue
        arcs = [
            (a, b)
            for a, b in pairwise(order)
            if spans[b][0] - spans[a][1] - 1 <= 30 and (a, b) in edges
        ]
        yield order, arcs, "complete" if len(arcs) == len(order) - 1 else "missing"


def paths(d):
    """Nontrivial directed paths, exactly one visit per selected edge."""
    nxt = dict(zip(d.old, d.new))
    require(len(nxt) == len(d) == d.new.nunique(), "Branching selection")
    seen = set()
    chains = []
    for a in sorted(set(nxt) - set(nxt.values())):
        chain = [a]
        while chain[-1] in nxt:
            k = chain[-1]
            require(k not in seen, "Repeat")
            seen.add(k)
            chain.append(nxt[k])
        chains.append(chain)
    require(len(seen) == len(d), "Cycle")
    return chains


def supported(ends):
    by = defaultdict(list)
    for (s, k), (a, b, h, t) in ends.items():
        if h is not None and h == t:
            by[s, h].append((a, b))
    return by


def skipped(s, i, j, ends, index):
    _, a, _, t = ends[s, i]
    b, _, h, _ = ends[s, j]
    return (
        t is not None
        and t == h
        and any(a < x <= y < b for x, y in index.get((s, t), ()))
    )


def structural(d, s, ends, index):
    counts = Counter()
    for chain in paths(d):
        counts["paths"] += 1
        counts["multi"] += int(len(chain) >= 3)
        labels = {val for k in chain for val in ends[s, k][2:]}
        stable = len(labels) == 1 and None not in labels
        skip = sum(skipped(s, a, b, ends, index) for a, b in pairwise(chain))
        counts["skip"] += skip
        counts["clean_paths"] += int(stable and not skip)
        counts["clean_multi"] += int(len(chain) >= 3 and stable and not skip)
        for i, j in combinations(range(len(chain)), 2):
            if j <= i + 1:
                continue
            u, v = ends[s, chain[i]][3], ends[s, chain[j]][2]
            counts["inferred"] += 1
            counts["inferred_clear_same"] += int(u is not None and u == v)
            counts["inferred_wrong"] += int(None not in (u, v) and u != v)
    return {
        k: counts[k]
        for k in (
            "paths",
            "multi",
            "skip",
            "clean_paths",
            "clean_multi",
            "inferred",
            "inferred_clear_same",
            "inferred_wrong",
        )
    }


def dual_summary(pool, labels, ends, auto):
    """Reference-only diagnosis of pairs of top candidates sharing an old fragment."""
    ref = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
    chosen = set(zip(auto.seq, auto.old, auto.new))
    out = []
    for s, v in pool.groupby("seq"):
        c = Counter()
        for i, group in v.groupby("old"):
            both = [j for j in group.new if ref[s, i, j] == "correct"]
            c["predecessors"] += int(len(both) > 1)
            for a, b in combinations(sorted(both, key=lambda k: ends[s, k][:2]), 2):
                c["pairs"] += 1
                if ends[s, a][1] >= ends[s, b][0]:
                    c["overlap"] += 1
                    continue
                c["ordered"] += 1
                c["bridge_" + ref.get((s, a, b), "absent")] += 1
                c["chain_selected"] += int((s, i, a) in chosen and (s, a, b) in chosen)
                c["shortcut_selected"] += int((s, i, b) in chosen)
        out.append(
            dict(
                seq=s,
                **{
                    k: c[k]
                    for k in (
                        "predecessors",
                        "pairs",
                        "overlap",
                        "ordered",
                        "bridge_absent",
                        "bridge_correct",
                        "bridge_wrong",
                        "bridge_unknown",
                        "bridge_returns",
                        "chain_selected",
                        "shortcut_selected",
                    )
                }
            )
        )
    return pd.DataFrame(out)
