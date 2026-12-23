"""Propose duplicate tracks, pack conservative continuations, and fuse into copies."""

from itertools import combinations
from collections import defaultdict
from pathlib import Path

from paths_opt import packing, choose
from context import load, frames, iou
from strata import np, pd, require, PAIR


def tracks(folder):
    path = folder / "sort.txt"
    raw = load(path) if path.stat().st_size else np.empty((0, 7))
    by = defaultdict(dict)
    pairs = set()
    for t, rows in frames(raw).items():
        for row in rows:
            by[int(row[1])][t] = row[2:6].copy()
        for i, j in zip(*np.where(np.triu(iou(rows, rows), k=1) >= 0.30)):
            pairs.add(tuple(sorted([int(rows[i, 1]), int(rows[j, 1])])))
    return dict(by), sorted(pairs)


def overlap(a, b):
    lo = np.maximum(a[..., :2], b[..., :2])
    hi = np.minimum(a[..., :2] + a[..., 2:], b[..., :2] + b[..., 2:])
    inter = np.prod(np.maximum(0, hi - lo), axis=-1)
    return inter / (np.prod(a[..., 2:], axis=-1) + np.prod(b[..., 2:], axis=-1) - inter)


def describe(by, i, j):
    a, b = by[i], by[j]
    common = sorted(a.keys() & b.keys())
    x, y = [np.stack([p[t] for t in common]) for p in [a, b]]
    u = overlap(x, y)
    size = np.maximum(np.sqrt(x[:, 2:].prod(axis=1)), 1)
    shift = ((x - y)[:, :2] + 0.5 * (x - y)[:, 2:]) / size[:, None]
    spread = np.median(np.linalg.norm(shift - np.median(shift, axis=0), axis=1))
    high = (
        np.median(u) >= 0.65
        and np.mean(u >= 0.5) >= 0.8
        and spread <= 0.15
        and len(u) >= 3
    )
    return dict(
        a=i,
        b=j,
        shared=len(u),
        peak=u.max(),
        median=np.median(u),
        fraction=np.mean(u >= 0.5),
        spread=spread,
        strong=high,
        suspect=u.max() >= 0.50,
        focus=common[int(u.argmax())],
    )


def proposals(front, videos):
    rows = []
    summary = []
    for s in videos:
        by, pairs = tracks(front / s)
        active = {}
        coincident = gap = 0
        for k, b in sorted(by.items(), key=lambda p: min(p[1])):
            active = {i: z for i, z in active.items() if max(z) >= min(b)}
            for z in active.values():
                if b.keys().isdisjoint(z):
                    gap += 1
                else:
                    coincident += 1
            active[k] = b
        rows.extend(dict(seq=s, **describe(by, i, j)) for i, j in pairs)
        summary.append(
            dict(
                seq=s,
                fragments=len(by),
                coexist=coincident,
                gap_only=gap,
                candidates=len(pairs),
            )
        )
    return pd.DataFrame(
        rows,
        columns=[
            "seq",
            "a",
            "b",
            "shared",
            "peak",
            "median",
            "fraction",
            "spread",
            "strong",
            "suspect",
            "focus",
        ],
    ), pd.DataFrame(summary)


def fuse(by, ids):
    """One node per observed source per time. Dynamic program on the layered DAG."""
    ids = sorted(ids, key=lambda k: (-len(by[k]), k))
    candidates = defaultdict(list)
    for k in ids:
        for t, box in by[k].items():
            candidates[t].append((k, box))
    times = sorted(candidates)
    require(bool(times), "Empty group")
    back = []
    fixed = {}
    mean = {}
    for pos, t in enumerate(times):
        keys = np.array([i for i, _ in candidates[t]])
        boxes = np.stack([b for _, b in candidates[t]])
        fixed[t] = (keys[0], boxes[0])
        mean[t] = (-1, boxes.mean(axis=0))
        if pos == 0:
            cost = np.zeros(len(keys))
        else:
            jump = 1 - overlap(prev[:, None, :], boxes[None, :, :])
            dist = (
                cost[:, None]
                + jump / (t - times[pos - 1])
                + 0.05 * (prevkeys[:, None] != keys[None, :])
            )
            back.append(dist.argmin(axis=0))
            cost = dist.min(axis=0)
        prev, prevkeys = boxes, keys
    index = int(cost.argmin())
    best = {}
    for pos in reversed(range(len(times))):
        t = times[pos]
        best[t] = candidates[t][index]
        if pos:
            index = int(back[pos - 1][index])
    return dict(longer=fixed, average=mean, continuous=best)


def joint_choices(graph, overlaps):
    """Unconfirmed duplicates cannot authorize continuation or ID propagation."""
    out = []
    for s, v in graph.groupby("seq"):
        p = overlaps[(overlaps.seq == s) & overlaps.suspect]
        blocked = set(p.a) | set(p.b)
        safe = v[~(v.old.isin(blocked) | v.new.isin(blocked))]
        out.append(choose(safe, "path")[PAIR].assign(method="unify"))
    return pd.concat(out, ignore_index=True)


def schedule(overlaps):
    """Non-overlapping first batch of duplicate checks. Keep the rest queued."""
    result = overlaps.copy()
    result["batch"] = False
    for s, v in result[result.suspect].groupby("seq"):
        value = 1 + v.strong.astype(float) + v["median"] + v.fraction
        pick = packing(
            [[(s, r.a), (s, r.b)] for r in v.itertuples()],
            np.ones(len(v)),
            len(v),
            value.to_numpy(),
        )
        result.loc[v.index[pick], "batch"] = True
    return result
