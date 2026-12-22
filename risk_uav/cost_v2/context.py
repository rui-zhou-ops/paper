"""Compute point-in-time context for frozen tracker candidates, without ground truth."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load(path):
    data = np.loadtxt(path, delimiter=",", ndmin=2)[:, :7]
    return data[(data[:, 4] > 0) & (data[:, 5] > 0)]


def frames(data):
    by = defaultdict(list)
    for row in data:
        by[int(row[0])].append(row)
    return {t: np.array(group) for t, group in by.items()}


def iou(x, y):
    left = np.maximum(x[:, None, 2:4], y[None, :, 2:4])
    right = np.minimum(
        x[:, None, 2:4] + x[:, None, 4:6], y[None, :, 2:4] + y[None, :, 4:6]
    )
    a = np.maximum(0, right - left).prod(axis=2)
    return a / (x[:, 4:6].prod(1)[:, None] + y[:, 4:6].prod(1)[None, :] - a)


def signals(primary, other, det):
    """Per-box same-frame evidence. Secondary matches use unique mutual best IoU."""
    tracks = defaultdict(list)
    absent = np.empty((0, 7))
    for t, x in sorted(primary.items()):
        y = other.get(t, absent)
        d = det.get(t, absent)
        z = np.zeros((len(x), 6))
        z[:, 0] = -1
        if len(y):
            cross = iou(x, y)
            a = cross.argmax(1)
            v = cross.max(1)
            good = (v >= 0.5) & (cross.argmax(0)[a] == np.arange(len(x)))
            z[good, 0] = y[a[good], 1]
            z[:, 1] = v
            z[good, 2] = y[a[good], 6]
        if len(d):
            q = iou(x, d)
            z[:, 3] = q.max(1)
            z[:, 4] = np.where(q.max(1) >= 0.4, d[q.argmax(1), 6], 0)
        nearby = iou(x, x)
        np.fill_diagonal(nearby, 0)
        z[:, 5] = nearby.max(1)
        for row in np.column_stack((x, z)):
            tracks[int(row[1])].append(row)
    return {k: np.asarray(v) for k, v in tracks.items()}


def describe(a):
    ids = a[:, 7]
    known = ids[ids >= 0]
    if len(known):
        v, c = np.unique(known, return_counts=True)
        dominant = v[np.argmax(c)]
        support = c.max() / len(a)
    else:
        dominant = -1
        support = 0
    w, h = a[:, 4:6].mean(axis=0)
    return dominant, {
        "support": support,
        "cross": a[:, 8].mean(),
        "other_score": a[:, 9].mean(),
        "det_iou": a[:, 10].mean(),
        "confidence": a[:, 11].mean(),
        "peak_det": a[:, 11].max(),
        "crowd": a[:, 12].max(),
        "aspect": np.log(w / h),
        "side": min(w, h),
        "area": w * h,
    }


def extract(group, tracks):
    @lru_cache(None)
    def before(k, t):
        tr = tracks[k]
        past = tr[: np.searchsorted(tr[:, 0], t)]
        return describe(past[-5:])

    @lru_cache(None)
    def after(k, t):
        tr = tracks[k]
        return describe(tr[: np.searchsorted(tr[:, 0], t, side="right")])

    values = []
    for r in group.itertuples():
        a, old = before(r.old, r.start)
        b, new = after(r.new, r.start + r.delay)
        relation = 0 if min(a, b) < 0 else (1 if a == b else -1)
        values.append(
            dict(
                relation=relation,
                consensus=relation * min(old["support"], new["support"]),
                **{"pre_" + k: v for k, v in old.items()},
                **{"post_" + k: v for k, v in new.items()},
            )
        )
    return pd.DataFrame(values, index=group.index)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--toolkit", type=Path, required=True)
    p.add_argument("--pilot", type=Path, default=HERE.parents[1] / "uavdt_pilot")
    p.add_argument("--out", type=Path, default=HERE / "data")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    ids = ["seq", "new", "old", "start", "delay"]
    inputs = {
        s: pd.read_csv(HERE.parent / "data" / f"{s}30.csv.gz", usecols=ids)
        for s in ("SORT", "ByteTrack")
    }
    chunks = {s: [] for s in inputs}
    for seq in sorted(inputs["SORT"].seq.unique()):
        paths = {
            "SORT": args.toolkit / "RES_MOT/FRCNN/SORT" / f"{seq}.txt",
            "ByteTrack": args.pilot / "data/modern_tracker" / f"{seq}.txt",
        }
        a, b = [frames(load(p)) for p in paths.values()]
        detections = frames(load(args.toolkit / f"RES_DET/det_FRCNN/{seq}.txt"))
        for name, tracker, other in [("SORT", a, b), ("ByteTrack", b, a)]:
            keys = inputs[name].loc[inputs[name].seq == seq]
            context = extract(keys, signals(tracker, other, detections))
            chunks[name].append(pd.concat([keys, context], axis=1))
        print(seq, flush=True)
    for name, blocks in chunks.items():
        pd.concat(blocks).sort_index().to_csv(
            args.out / f"{name}30_context.csv.gz",
            index=False,
            float_format="%.9g",
            compression={"method": "gzip", "mtime": 0},
        )


if __name__ == "__main__":
    main()
