"""Offline camera registration against an annotated reference frame. No identity labels."""

from pathlib import Path
from hashlib import sha256
import argparse
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SOURCES = {14: "strata", 15: "paths", 16: "attributes"}
ANCHORS = {
    "M0702": 389,
    "M0204": 175,
    "M0402": 205,
    "M0605": 394,
    "M0704": 416,
    "M1005": 269,
    "M1306": 600,
    "M0206": 280,
    "M0207": 443,
    "M1006": 354,
}
STEP = 8


def roster():
    rows = []
    for node, folder in SOURCES.items():
        data = pd.read_csv(HERE / "results" / folder / "roster.csv")
        rows.append(data[data.seq.isin(ANCHORS)].assign(node=node))
    v = pd.concat(rows, ignore_index=True)
    if set(v.seq) != set(ANCHORS) or len(v) != len(ANCHORS):
        raise ValueError("Wrong video list")
    return v


def match(cur, ref):
    import cv2

    p, d = cur
    q, e = ref
    if d is None or e is None or min(len(d), len(e)) < 30:
        return
    pairs = cv2.BFMatcher().knnMatch(d, e, k=2)
    hits = sorted(
        (a.distance, a.queryIdx, a.trainIdx)
        for a, b in pairs
        if a.distance < 0.74 * b.distance
    )
    seen = set()
    keys = []
    for _, u, v in hits:
        if v not in seen:
            keys.append((u, v))
            seen.add(v)
    if len(keys) < 25:
        return
    x, y = np.array([(p[i].pt, q[j].pt) for i, j in keys], float).transpose(1, 0, 2)
    fit = np.arange(len(x)) % 5 != 0
    h, consensus = cv2.findHomography(
        x[fit], y[fit], cv2.RANSAC, 3.0, maxIters=4000, confidence=0.999
    )
    if h is None or not np.isfinite(h).all() or consensus.sum() < 18:
        return
    mapped = cv2.perspectiveTransform(x[:, None, :], h)[:, 0]
    residual = np.linalg.norm(mapped - y, axis=1)
    good = fit & (residual <= 3)
    support = cv2.contourArea(cv2.convexHull(np.float32(y[good]))) / (1024 * 540)
    validation = residual[~fit]
    if support < 0.08 or (validation <= 4).sum() < 4 or np.median(validation) > 4:
        return
    return h, y[good], np.median(validation), support


def build(folder, r, out, anchor=None):
    import cv2

    cv2.setNumThreads(1)
    cv2.setRNGSeed(321)
    sift = cv2.SIFT_create(nfeatures=2500, contrastThreshold=0.022)
    f = folder / "front" / r.seq / "sort.txt"
    if sha256(f.read_bytes()).hexdigest() != r.sort_sha256:
        raise ValueError("Changed tracks")
    tracks = np.loadtxt(f, delimiter=",")

    def path(t):
        return folder / "frames" / r.seq / f"img{t:06d}.jpg"

    def features(t):
        im = cv2.imdecode(
            np.frombuffer(path(t).read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE
        )
        if im.shape != (540, 1024):
            raise ValueError("Unexpected dimensions")
        mask = np.full(im.shape, 255, np.uint8)
        for x, y, w, h in tracks[tracks[:, 0] == t, 2:6]:
            cv2.rectangle(
                mask, (int(x) - 3, int(y) - 3), (int(x + w) + 3, int(y + h) + 3), 0, -1
            )
        return sift.detectAndCompute(im, mask)

    digest = sha256()
    for t in range(1, r.frames + 1):
        digest.update(path(t).read_bytes())
    if digest.hexdigest() != r.frames_sha256:
        raise ValueError("Changed video")
    anchor = anchor if anchor is not None else ANCHORS[r.seq]
    ref = features(anchor)
    keys = sorted(set(range(1, r.frames + 1, STEP)) | {anchor, r.frames})
    records = []
    points = []
    for t in keys:
        res = match(features(t), ref)
        if res is None:
            continue
        h, q, err, support = res
        records.append([t, err, support, *h.ravel()])
        points.extend((t, *a) for a in q)
    if not records:
        raise ValueError("No registration")
    print(
        r.seq,
        len(records),
        len(keys),
        round(float(np.median(np.array(records)[:, 1])), 3),
        flush=True,
    )
    with (out / (r.seq + ".npz")).open("xb") as f:
        np.savez_compressed(
            f,
            attempted=keys,
            records=records,
            points=points,
            source=r.frames_sha256,
            tracks=r.sort_sha256,
            anchor=anchor,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    for r in roster().itertuples():
        build(a.root / f"node{r.node}", r, a.out)
