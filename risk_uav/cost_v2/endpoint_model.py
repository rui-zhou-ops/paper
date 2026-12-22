"""Learn endpoint support using other video groups. Inputs are offline SORT tracks."""

import argparse
import os
import sys
from pathlib import Path

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from context import describe, frames, load, signals
from study import FOLD, HERE, probability


def location(a):
    wh = a[:, 4:6]
    xy = a[:, 2:4] + wh / 2
    diag = np.linalg.norm(wh, axis=1).mean()
    steps = np.diff(xy, axis=0)
    dist = np.linalg.norm(steps, axis=1)
    d = max(1, a[-1, 0] - a[0, 0])
    dx, dy = xy[-1] - xy[0]
    border = np.minimum(xy, np.array([1024, 540]) - xy).min(1)
    return {
        "x": xy[:, 0].mean() / 1024,
        "y": xy[:, 1].mean() / 540,
        "diag": diag,
        "dx": abs(dx) / diag / d,
        "dy": abs(dy) / diag / d,
        "drift": np.linalg.norm(xy[-1] - xy[0]) / diag / d,
        "speed": dist.sum() / diag / d,
        "max_step": dist.max(initial=0) / diag,
        "variation": np.log(wh).std(axis=0).mean(),
        "border": border.min() / diag,
        "last_det": a[:, 11].min(),
        "weak_det": (a[:, 11] < 0.5).mean(),
        "matched": (a[:, 7] >= 0).mean(),
        "duration": d,
        "length": len(a),
        **describe(a)[1],
    }


def inputs(track, head):
    # No annotation, file name, absolute ID or group code in the model input.
    block = track[:30] if head else track[-30:]
    edge = block[:5] if head else block[-5:]
    return dict(
        head=int(head),
        age=np.log1p(len(track)),
        **location(edge),
        **{"wide_" + k: v for k, v in location(block).items()},
    )


def supported(track, head, owners):
    edge = track[:5] if head else track[-5:]
    matches = [
        owners[int(r[0]), int(r[1])] for r in edge if (int(r[0]), int(r[1])) in owners
    ]
    return int(len(matches) >= 3 and len(set(matches)) == 1)


def extract(toolkit, pilot):
    sys.path.insert(0, str(pilot.resolve()))
    from analyze import load_tracks
    from association import match_frame

    seqs = pd.read_csv(HERE.parent / "data/SORT30_audit.csv").seq
    rows = []
    for seq in seqs:
        sort = toolkit / "RES_MOT/FRCNN/SORT" / f"{seq}.txt"
        tracks = signals(
            frames(load(sort)),
            frames(load(pilot / "data/modern_tracker" / f"{seq}.txt")),
            frames(load(toolkit / "RES_DET/det_FRCNN" / f"{seq}.txt")),
        )
        ref = load_tracks(toolkit / "GT" / f"{seq}_gt.txt")
        observed = load_tracks(sort)
        owners = {
            (t, p): g
            for t, b in observed.items()
            for g, p in match_frame(ref[t], b, iou_threshold=0.5).items()
        }
        for tid, track in sorted(tracks.items()):
            for head in (False, True):
                rows.append(
                    dict(
                        seq=seq,
                        tid=tid,
                        frame=int(track[0 if head else -1, 0]),
                        label=supported(track, head, owners),
                        **inputs(track, head),
                    )
                )
        print(seq, len(tracks), flush=True)
    return pd.DataFrame(rows)


def train(table):
    fold = table.seq.str[:3].map(FOLD)
    if fold.isna().any():
        raise ValueError("Unknown group")
    y = table.label.to_numpy(bool)
    x = table.drop(columns=["seq", "tid", "frame", "label"]).to_numpy(float)
    score = np.full(len(y), np.nan)
    results = []
    for i in range(5):
        test = fold.eq(i).to_numpy()
        if not test.any() or set(table.seq[test]) & set(table.seq[~test]):
            raise ValueError("Incomplete or overlapping split")
        score[test] = probability(x, y, ~test, test)
        results.append(
            {
                "fold": i,
                "train": len(y) - int(test.sum()),
                "test": int(test.sum()),
                "positives": int(y[test].sum()),
                "auc": roc_auc_score(y[test], score[test]),
            }
        )
    if not np.isfinite(score).all():
        raise ValueError("Missing score")
    return table[["seq", "tid", "frame", "head"]].assign(quality=score), pd.DataFrame(
        results
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--toolkit", type=Path, required=True)
    p.add_argument("--pilot", type=Path, default=HERE.parents[1] / "uavdt_pilot")
    p.add_argument("--out", type=Path, default=HERE / "results")
    opts = p.parse_args()
    opts.out.mkdir(exist_ok=True, parents=True)
    table = extract(opts.toolkit, opts.pilot)
    scores, metrics = train(table)
    for name, data in [("endpoint_scores", scores), ("endpoint_folds", metrics)]:
        data.to_csv(opts.out / f"{name}.csv", index=False, float_format="%.10g")
    print(metrics)
