"""Supplementary image diagnostic only. Never correct a track or a score."""

from fixed_pilot import BASE, VIDEOS
import cv2
import numpy as np
import pandas as pd
from motion25_evidence import mask_for, registration
from context import frames, load


def estimate(seq):
    boxes = frames(load(BASE / "front" / seq / "sort_full.txt"))
    checks = []
    for f in range(1, VIDEOS[seq] + 1, 25):
        im = cv2.imdecode(
            np.fromfile(BASE / "frames" / seq / f"img{f:06d}.jpg", np.uint8), 0
        )
        mask = mask_for(im, boxes.get(f, np.empty((0, 7)))[:, 2:6])
        mask[:30] = 0
        if f == 1:
            origin, origin_mask = im, mask
            continue
        a, ratio, err = registration(origin, im, origin_mask, mask)
        # Displacement at the four image corners and the centre, vs the FIRST frame.
        h, w = im.shape
        p = np.array(
            [
                [0, 0, 1],
                [0, h - 1, 1],
                [w - 1, 0, 1],
                [w - 1, h - 1, 1],
                [w / 2, h / 2, 1],
            ]
        )
        shift = (
            np.linalg.norm((p @ a.T - p)[:, :2], axis=1).max()
            if a is not None
            else np.nan
        )
        checks.append([seq, f, shift, ratio, err])
    return checks


if __name__ == "__main__":
    df = pd.DataFrame(
        sum([estimate(s) for s in VIDEOS], []),
        columns=["seq", "frame", "max_shift_px", "inlier_ratio", "validation_error_px"],
    )
    df.to_csv(BASE / "stability.csv", index=False, mode="x", lineterminator="\n")
    print(df.groupby("seq").max_shift_px.agg(["size", "count", "median", "max"]))
    print(df.groupby("seq").max_shift_px.quantile(0.95))
