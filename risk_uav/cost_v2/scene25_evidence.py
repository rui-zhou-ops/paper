"""25K. Development-only endpoint observations and reference-side failure mechanisms."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from context import frames, load
from motion25_fit import BATCH, PAIR, development, require
from proximal_freeze import Checked
from proximal_history import (
    READERS,
    boxes,
    load_tracks,
    match_frame,
    overlap,
    reference,
    tracks,
)

END = [
    "head",
    "size",
    "x",
    "y",
    "border",
    "elongation",
    "stability",
    "speed",
    "duration",
    "density",
    "observations",
    "det3",
    "byte3",
    "byte_unique",
    "quality3",
    "det_avg",
]
SCENE = [
    "s_size",
    "s_border",
    "s_stable",
    "s_short",
    "s_quality",
    "s_byte",
    "s_density",
    "s_elongation",
]
MID = ["m_total", "m_long", "m_near", "m_distance", "m_long_distance"]
REASONS = ("ok", "mixed", "assignment", "below50", "sparse", "disjoint")


def reason(votes, peaks):
    # Hierarchical and mutually exclusive. Neither weak overlap nor a missing
    # one-to-one match supplies a positive identity.
    hits = {i for i in votes if i is not None}
    n = sum(i is not None for i in votes)
    if len(hits) > 1:
        return "mixed"
    if n >= 3:
        return "ok"
    if sum(p >= 0.5 for p in peaks) >= 3:
        return "assignment"
    if sum(p >= 0.3 for p in peaks) >= 3:
        return "below50"
    return "sparse" if max(peaks) > 0 else "disjoint"


def center(b):
    return b[:2] + b[2:] * 0.5


def intermediate(a, b, by, spans):
    i = max(by[a])
    j = min(by[b])
    require(i < j <= i + 31, "Time ordering")
    p, q = by[a][i], by[b][j]
    start, end = center(p), center(q)
    scale = (p[2:].prod() * q[2:].prod()) ** 0.25
    distances = []
    full = []
    for k, first, last, n in spans:
        if not i < first <= last < j:
            continue
        err = max(
            np.linalg.norm(
                center(by[k][t]) - (start + (end - start) * ((t - i) / (j - i)))
            )
            / scale
            for t in (first, last)
        )
        distances.append(err)
        if n >= 3:
            full.append(err)
    return [
        len(distances),
        len(full),
        sum(e <= 1 for e in full),
        min([5.0, *distances]),
        min([5.0, *full]),
    ]


def features(ts, by, rel, byte, width, head):
    # Detected boxes, earlier quality estimates and second tracker only.
    obs = np.array([by[t] for t in ts])
    w, h = obs[:, 2:].T
    size = np.sqrt(w * h)
    xy = obs[:, :2] + 0.5 * obs[:, 2:]
    border = (
        np.minimum(obs[:, :2], [width, 540] - obs[:, :2] - obs[:, 2:]).min(axis=1)
        / size
    )
    speed = np.linalg.norm(np.diff(xy, axis=0), axis=1) / np.abs(np.diff(ts))
    match = []
    others = []
    for t in ts:
        raw = byte.get(t, np.empty((0, 7)))
        u = overlap(by[t], raw[:, 2:6])
        match.append(u.max(initial=0))
        if match[-1] >= 0.5:
            others.append(raw[u.argmax(), 1])

    def third(values):
        return sorted(values)[-3]

    return [
        int(head),
        np.log(np.median(size)),
        xy[0, 0] / width,
        xy[0, 1] / 540,
        np.median(border),
        np.log(w / h).mean(),
        np.log(size).std(),
        np.median(speed) / np.median(size),
        np.log1p(len(by)),
        len(ts) / (max(ts) - min(ts) + 1),
        len(ts),
        third([z.det for z in rel]),
        third(match),
        max((others.count(i) for i in set(others)), default=0),
        third([z.reliable for z in rel]),
        np.mean([z.det for z in rel]),
    ]


def scene(g, short):
    return [
        g["size"].median(),
        (g.border < 0.25).mean(),
        g.stability.mean(),
        short,
        g.quality3.mean(),
        g.byte3.mean(),
        g.density.mean(),
        g.elongation.abs().median(),
    ]


def one(folder, r, t, d, reader):
    path = folder / "front" / r.seq
    for k in ("sort", "byte"):
        require(
            sha256((path / (k + ".txt")).read_bytes()).hexdigest()
            == getattr(r, k + "_sha256"),
            "Changed track input",
        )
    by = tracks(path)[0]
    if not by:
        require(d.empty and r.events == 0, "Unexpected empty sequence")
        return [], []
    byte = frames(load(path / "byte.txt")) if (path / "byte.txt").stat().st_size else {}
    rel = {(z.track, z.t): z for z in t["boxes"][t["boxes"].seq == r.seq].itertuples()}
    raw = load_tracks(path / "sort.txt")
    gt = reference(reader, r)
    owner = {
        (f, k): j
        for f in raw.keys() & gt.keys()
        for j, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
    }
    endpoints = []
    labels = {}
    spans = []
    for k, track in sorted(by.items()):
        spans.append((k, min(track), max(track), len(track)))
        if len(track) < 3:
            continue
        for head in (False, True):
            ts = sorted(track, reverse=not head)[:5]
            vec = features(ts, track, [rel[k, u] for u in ts], byte, r.width, head)
            votes = [owner.get((u, k)) for u in ts]
            peaks = [overlap(track[u], boxes(gt, u)).max(initial=0) for u in ts]
            status = reason(votes, peaks)
            labels[k, head] = (
                next((i for i in votes if i is not None), None)
                if status == "ok"
                else None
            )
            endpoints.append(
                dict(
                    seq=r.seq,
                    track=k,
                    reason=status,
                    **dict(zip(END, vec, strict=True)),
                )
            )
    g = pd.DataFrame(endpoints)
    summary = scene(g, np.mean([len(tr) < 3 for tr in by.values()]))
    middle = []
    for z in d.itertuples():
        i, j = labels[z.old, False], labels[z.new, True]
        expected = (
            "unknown" if i is None or j is None else ("correct" if i == j else "wrong")
        )
        require(expected == z.audit, "Strict identity mismatch")
        mid = intermediate(z.old, z.new, by, spans)
        require(not z.skipped or mid[1] > 0, "Missing true intermediate")
        middle.append(
            {
                **{k: getattr(z, k) for k in PAIR},
                **dict(zip(MID + SCENE, mid + summary, strict=True)),
            }
        )
    return endpoints, middle


def build(root, j, out):
    require(
        sha256((j / "evidence/features.csv").read_bytes()).hexdigest()
        == "151743fa13736ba19429c05c402100a5006f1ebc57c963f481e8eac7381fbf94",
        "Wrong J evidence",
    )
    data, v = development(root, j / "evidence")
    e = []
    m = []
    for i in BATCH:
        folder = root / f"node{i}"
        t = data[i][0]
        with READERS.get(i, Checked)(folder) as reader:
            for r in t["roster"].itertuples():
                a, b = one(folder, r, t, v[v.seq == r.seq], reader)
                e.extend(dict(node=i, **row) for row in a)
                m.extend(b)
        print(i, len(e), len(m), flush=True)
    ends = pd.DataFrame(e)
    x = pd.DataFrame(m)
    require(
        not ends.duplicated(["seq", "track", "head"]).any()
        and not x.duplicated(PAIR).any(),
        "Repeated key",
    )
    require(
        np.isfinite(x[MID + SCENE]).all().all() and np.isfinite(ends[END]).all().all(),
        "Missing features",
    )
    v = v.merge(x, on=PAIR, validate="one_to_one")
    require(len(v) == 5510 and set(ends.node) == set(BATCH), "Missing observations")
    out.mkdir(parents=True, exist_ok=False)
    for name, frame in (("endpoints", ends), ("edges", v)):
        file = out / (name + ".csv")
        frame.to_csv(file, index=False, lineterminator="\n")
        file.with_suffix(".sha256").write_text(sha256(file.read_bytes()).hexdigest())


def cached(folder, name):
    path = folder / (name + ".csv")
    require(
        sha256(path.read_bytes()).hexdigest()
        == path.with_suffix(".sha256").read_text(),
        "Changed cache",
    )
    return pd.read_csv(path, float_precision="round_trip")


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "j", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    build(args.root, args.j, args.out)
