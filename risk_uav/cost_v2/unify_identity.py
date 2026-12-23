"""Conditional identity diagrams from real responses. Never persist a replacement track."""

from pathlib import Path
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import pairwise, combinations

from unify_overlap import tracks, fuse, overlap, pd, np, require
from unify_eval import geometry, coeval, write
from joint_observed import load_study
from joint_postreview import evidence


def resolve(by, positive, negative, edges):
    """Connect identity components first, then adjacent interval blocks only."""
    adj = defaultdict(set)
    for i, j in positive:
        adj[i].add(j)
        adj[j].add(i)
    seen = set()
    for seed in sorted(adj):
        if seed in seen:
            continue
        stack = [seed]
        ids = set()
        while stack:
            k = stack.pop()
            if k in ids:
                continue
            ids.add(k)
            stack.extend(adj[k] - ids)
        seen.update(ids)
        if any(i in ids and j in ids for i, j in negative):
            yield "contradiction", [], []
            continue
        groups = []
        stop = -1
        for k in sorted(ids, key=lambda i: (min(by[i]), i)):
            if min(by[k]) > stop:
                groups.append([])
            groups[-1].append(k)
            stop = max(stop, max(by[k]))
        status = "proposed"
        blocks = []
        for group in groups:
            for a, b in combinations(group, 2):
                common = by[a].keys() & by[b].keys()
                if common and min(overlap(by[a][t], by[b][t]) for t in common) < 0.30:
                    status = "spatial_conflict"
            blocks.append((group, fuse(by, group)["continuous"]))
        links = []
        for (left, a), (right, b) in pairwise(blocks):
            i, j = a[max(a)][0], b[min(b)][0]
            if (i, j) not in edges or min(b) - max(a) - 1 > 30:
                if status == "proposed":
                    status = "missing_edge"
            else:
                links.append((i, j))
        # Blocks retain original source IDs per frame for audit. A failed check
        # suppresses all direct connections, even when a partial path exists.
        yield status, blocks, links if status == "proposed" else []


def replay17(base, archive):
    _, v = load_study(
        base, base / "node17-review.html", base / "node17-review.json", archive
    )
    from joint_review import inputs

    data = inputs(base)
    metrics = Counter()
    visual = []
    for (arm, s), d in v.groupby(["arm", "seq"]):
        folder = (base if arm == "primary" else base / arm) / "front" / s
        by, _ = tracks(folder)
        _, _, _, gt, _ = evidence(folder / "sort.txt", s, archive)
        t = data[arm]["attributes"]
        edges = set(map(tuple, t.loc[t.seq.eq(s), ["old", "new"]].to_numpy()))
        for _, g in d.groupby("item"):
            yes = g[g.human.eq("same")]
            no = g[g.human.eq("different")]
            for state, blocks, links in resolve(
                by, list(zip(yes.old, yes.new)), list(zip(no.old, no.new)), edges
            ):
                metrics["groups"] += 1
                metrics[state] += 1
                metrics["arcs"] += len(links)
                is_overlap = any(len(ids) > 1 for ids, _ in blocks)
                metrics["overlap"] += int(is_overlap)
                metrics["overlap_proposed"] += int(is_overlap and state == "proposed")
                for ids, output in blocks:
                    if len(ids) < 2:
                        continue
                    removed = sum(len(by[k]) for k in ids) - len(output)
                    metrics["no_common"] += int(removed == 0)
                    metrics["shared_blocks"] += int(removed > 0)
                    visual.extend(coeval(by, ids, gt))
    columns = [
        "groups",
        "overlap",
        "shared_blocks",
        "no_common",
        "proposed",
        "overlap_proposed",
        "spatial_conflict",
        "missing_edge",
        "contradiction",
        "arcs",
    ]
    return dict(
        prior_structure=pd.DataFrame([{k: metrics[k] for k in columns}]),
        prior_geometry=geometry(pd.DataFrame(visual)),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("base17", "toolkit-zip", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    write(replay17(a.base17, a.toolkit_zip), a.out)
