"""25J. Read only locked development inputs. No identity references in this module."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from context import frames, load
from proximal_freeze import PUBLIC, frozen, read_locked
from proximal_history import PAIR, raw, require, view
from unify_overlap import overlap, tracks

BATCH = (19, 20, 21, 22)
GROUPS = ("reliability", "multiframe", "effort", "proximal")
cv2.setNumThreads(1)
cv2.ocl.setUseOpenCL(False)


def stages(root):
    seen = set()
    for i, name in zip(BATCH, GROUPS, strict=True):
        current = root / f"node{i}"
        receipt = PUBLIC.parent / name
        if i == 22:
            frozen(current)
        read_locked(root / "node22" / f"evidence{i}", PUBLIC / f"evidence{i}")
        data = view(root / "node22", i)
        roster = data["roster"]
        pd.testing.assert_frame_equal(roster, pd.read_csv(receipt / "roster.csv"))
        ids = {int(s[3:10]) for s in roster.seq}
        require(len(ids) == len(roster) and not ids & seen, "Repeated camera")
        seen.update(ids)
        edges = raw(data)
        yield i, current, roster, edges.loc[edges.eligible, PAIR]
    require(len(seen) == 24, "Wrong development set")


def mask_for(im, boxes):
    mask = np.full(im.shape, 255, np.uint8)
    for x, y, w, h in boxes:
        cv2.rectangle(
            mask, (int(x) - 4, int(y) - 4), (int(x + w) + 4, int(y + h) + 4), 0, -1
        )
    return mask


def registration(prev, cur, ma, mb):
    # Hold back one in five valid tracks from the robust similarity fit.
    missing = (None, 0.0, np.nan)
    if min(np.mean(ma > 0), np.mean(mb > 0)) < 0.25:
        return missing
    x = cv2.goodFeaturesToTrack(prev, 300, 0.01, 16, mask=ma, blockSize=5)
    if x is None or len(x) < 30:
        return missing
    cfg = {"winSize": (19, 19), "maxLevel": 3, "criteria": (3, 20, 0.03)}
    y, ok, _ = cv2.calcOpticalFlowPyrLK(prev, cur, x, None, **cfg)
    back, valid, _ = cv2.calcOpticalFlowPyrLK(cur, prev, y, None, **cfg)
    x, y, back = (a[:, 0] for a in (x, y, back))
    good = (ok[:, 0] > 0) & (valid[:, 0] > 0) & (np.linalg.norm(x - back, axis=1) <= 1)
    good &= ((y >= 0) & (y < np.array(cur.shape[::-1]))).all(axis=1)
    ix = np.flatnonzero(good)
    ix = ix[mb[y[ix, 1].astype(int), y[ix, 0].astype(int)] != 0]
    if len(ix) < 30:
        return missing
    a, b = x[ix], y[ix]
    fit = np.arange(len(ix)) % 5 != 0
    mat, inlier = cv2.estimateAffinePartial2D(
        a[fit], b[fit], method=cv2.RANSAC, ransacReprojThreshold=2.0
    )
    if mat is None or not np.isfinite(mat).all():
        return missing
    support = cv2.contourArea(cv2.convexHull(a[fit][inlier.ravel() > 0])) / prev.size
    err = np.linalg.norm(a[~fit] @ mat[:, :2].T + mat[:, 2] - b[~fit], axis=1)
    ratio = float(inlier.mean())
    med = float(np.median(err))
    if (
        ratio < 0.6
        or support < 0.1
        or med > 2
        or not 0.95 <= np.linalg.norm(mat[:, 0]) <= 1.05
    ):
        return None, ratio, med
    return np.vstack([mat, [0.0, 0.0, 1.0]]), ratio, med


def observe(im, b, other, det):
    _x, _y, w, h = b
    H, W = im.shape
    x0, y0 = np.maximum(np.floor(b[:2]).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(b[:2] + b[2:]).astype(int), [W, H])
    area = max(0, x1 - x0) * max(0, y1 - y0)
    clip = max(0.0, 1.0 - area / (w * h))
    if min(x1 - x0, y1 - y0) >= 3:
        patch = cv2.resize(im[y0:y1, x0:x1], (24, 24), interpolation=cv2.INTER_AREA)
        contrast = patch.std()
        texture = cv2.Laplacian(patch, cv2.CV_32F).std() / (5.0 + contrast)
    else:
        contrast = texture = 0.0
    hits = overlap(b, det[:, 2:6])
    j = hits.argmax() if len(hits) else None
    support = 0.0 if j is None else hits[j] * det[j, 6]
    crowd = overlap(b, other).max(initial=0)
    unique = float((hits >= 0.5).sum() == 1 and crowd < 0.5 and clip < 0.1)
    return [support, crowd, unique, clip, contrast, texture]


def quality(samples, boxes, ts):
    support, crowd, unique, clip, contrast, texture = np.array(samples).T
    return {
        "third": sorted(support)[-3],
        "unique": unique.sum(),
        "crowd": crowd.max(),
        "clip": clip.max(),
        "stable": np.std(np.log(boxes[:, 2:]), axis=0).sum(),
        "density": len(ts) / (ts.max() - ts.min() + 1),
        "contrast": np.median(contrast),
        "texture": np.median(texture),
        "spread": np.std(support),
        "best": max(support),
    }


def motion(t, u, x, y, scale):
    # Old tail and new head are at index zero. Both velocities point forward in time.
    def fit(ts, xy):
        d = ts[1:] - ts[0]
        v = np.median((xy[1:] - xy[0]) / d[:, None], axis=0)
        err = np.linalg.norm((xy[1:] - xy[0]) - v * d[:, None], axis=1).mean()
        return v, err / scale

    a, sa = fit(t, x)
    b, sb = fit(u, y)
    dt = u[0] - t[0]
    require(1 <= dt <= 31, "Order")
    delta = y[0] - x[0]

    def norm(v):
        return np.linalg.norm(v) / scale

    f, r = norm(a * dt - delta), norm(b * dt - delta)
    return {
        "forward": f,
        "reverse": r,
        "worst": max(f, r),
        "balance": abs(f - r),
        "middle": norm(0.5 * (a + b) * dt - delta),
        "velocity": norm(a - b),
        "jitter": max(sa, sb),
        "turn": 1 - a @ b / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-8),
    }


def sequence(root, r, edges):
    cv2.setRNGSeed(25010)
    folder = root / "front" / r.seq
    for name in ("sort", "detections"):
        require(
            sha256((folder / (name + ".txt")).read_bytes()).hexdigest()
            == getattr(r, name + "_sha256"),
            "Changed tracks",
        )
    by = tracks(folder)[0]
    raw = frames(load(folder / "sort.txt")) if by else {}
    dp = folder / "detections.txt"
    det = frames(load(dp)) if dp.stat().st_size else {}
    empty = np.empty((0, 7))
    need = defaultdict(set)
    ends = {}
    for side, ids in (("old", edges.old), ("new", edges.new)):
        for k in set(ids):
            ts = np.array(sorted(by[k], reverse=side == "old")[:5])
            require(len(ts) >= 3, "Short")
            boxes = np.stack([by[k][t] for t in ts])
            for t in ts:
                need[t].add(k)
            ends[side, k] = (ts, boxes)
    values = {}
    h = sha256()
    transforms = [None, np.eye(3)]
    stats = {}
    prev, prev_mask = None, None
    for t in range(1, r.frames + 1):
        blob = (root / "frames" / r.seq / f"img{t:06d}.jpg").read_bytes()
        h.update(blob)
        im = cv2.imdecode(np.frombuffer(blob, np.uint8), 0)
        require(im.shape == (540, r.width), "Size")
        obs = raw.get(t, empty)
        dets = det.get(t, empty)
        mask = mask_for(im, np.vstack([obs[:, 2:6], dets[:, 2:6]]))
        if t > 1:
            m, frac, err = registration(prev, im, prev_mask, mask)
            stats[t] = (m is not None, frac, err)
            transforms.append(m @ transforms[-1] if m is not None else np.eye(3))
        prev, prev_mask = im, mask
        for k in need[t]:
            values[k, t] = observe(im, by[k][t], obs[obs[:, 1] != k, 2:6], dets)
    require(h.hexdigest() == r.frames_sha256, "Changed images")
    inv = [None] + [np.linalg.inv(a) for a in transforms[1:]]

    def endpoint(k, t, b):
        x = b[:, :2] + 0.5 * b[:, 2:]
        q = quality([values[k, f] for f in t], b, t)
        xy = np.stack([inv[f] @ [*p, 1.0] for f, p in zip(t, x, strict=True)])
        return t, x, xy, np.sqrt(b[0, 2:].prod()), q

    windows = {key: endpoint(key[1], t, b) for key, (t, b) in ends.items()}
    output = []
    for edge in edges.to_dict("records"):
        t, x, px, a, q = windows["old", edge["old"]]
        u, y, py, b, v = windows["new", edge["new"]]
        scale = np.sqrt(a * b)
        valid, frac, err = np.array(
            [stats[f] for f in range(t.min() + 1, u.max() + 1)]
        ).T
        stable = valid.all()
        row = dict(
            **edge,
            C_ok=int(stable),
            C_fraction=valid.mean(),
            C_inlier=min(frac),
            C_residual=max(err) if stable else np.nan,
        )
        for key in q:
            row["R_" + key] = (
                max if key in ("crowd", "clip", "stable", "spread") else min
            )(q[key], v[key])
        obs = motion(t, u, x, y, scale)
        row.update({"T_" + k: z for k, z in obs.items()})
        if stable:

            def warp(points, mat=transforms[t[0]]):
                return (points @ mat.T)[:, :2]

            xx, yy = warp(px), warp(py)
            row["C_shift"] = np.linalg.norm(yy[0] - y[0]) / scale
            row["C_offset"] = np.linalg.norm(yy[0] - xx[0]) / scale
            row["C_change"] = row["C_offset"] - np.linalg.norm(y[0] - x[0]) / scale
            moved = motion(t, u, xx, yy, scale)
            row.update({"CT_" + k: z for k, z in moved.items()})
            row["CT_gain"] = obs["worst"] - moved["worst"]
        output.append(row)
    vals = [z for ok, _, z in stats.values() if ok]
    return output, {
        "seq": r.seq,
        "frames": r.frames,
        "transitions": r.frames - 1,
        "registered": len(vals),
        "median_validation_px": np.median(vals) if vals else None,
        "eligible": len(output),
        "compensated": sum(e["C_ok"] for e in output),
    }


def extract(root, out):
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    stats = []
    for i, current, roster, edges in stages(root):
        for r in roster.itertuples():
            d, z = sequence(current, r, edges[edges.seq == r.seq])
            rows.extend(d)
            stats.append(dict(node=i, **z))
            print(
                i, len(stats), len(rows), z["registered"], z["compensated"], flush=True
            )
    x = pd.DataFrame(rows)
    require(len(x) == 5510 and not x.duplicated(PAIR).any(), "Edges")
    x.to_csv(out / "features.csv", index=False)
    pd.DataFrame(stats).to_csv(out / "registration.csv", index=False)
    (out / "features.sha256").write_text(
        sha256((out / "features.csv").read_bytes()).hexdigest()
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    extract(args.root, args.out)
