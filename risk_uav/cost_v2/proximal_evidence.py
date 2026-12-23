"""Frozen, label-free endpoint and bidirectional local feature measurements."""

from argparse import ArgumentParser
from functools import lru_cache
from pathlib import Path
import cv2
from unify_overlap import np, pd, tracks, overlap, require, PAIR
from context import load, frames
from proximal_freeze import seal, read_locked
import reliability_freeze as v19
import multiframe_freeze as v20
import effort_freeze as v21

OLD = {19: v19, 20: v20, 21: v21}
cv2.setNumThreads(1)
cv2.ocl.setUseOpenCL(False)


def image_info(base, r, t):
    folder = base / "front" / r.seq
    by = tracks(folder)[0]
    det = frames(load(folder / "detections.txt"))
    raw = frames(load(folder / "sort.txt"))
    rel = t["boxes"].query("seq==@r.seq").set_index(["track", "t"])

    @lru_cache(44)
    def frame(f):
        a = cv2.imdecode(
            np.fromfile(base / "frames" / r.seq / f"img{f:06d}.jpg", np.uint8), 0
        )
        require(a.shape == (540, r.width), "Frame size")
        return a

    @lru_cache(None)
    def end(k, head):
        path = by[k]
        fs = sorted(path, reverse=not head)[:5]
        f = fs[0]
        b = path[f]
        other = raw[f][raw[f][:, 1] != k, 2:6]
        crowd = overlap(b, other).max(initial=0)
        x, y, w, h = b
        boxrows = [rel.loc[k, i] for i in fs]
        conf = []
        support = []
        for j in (-2, -1, 0, 1, 2):
            if f + j < 1 or f + j > r.frames:
                continue
            d = det.get(f + j, np.empty((0, 7)))
            u = overlap(b, d[:, 2:6])
            if j == 0:
                conf.append((u * d[:, 6]).max(initial=0))
            else:
                support.append(int((u >= 0.4).sum() == 1))
        return dict(
            count=len(fs),
            width=w,
            height=h,
            edge=min(x, y, r.width - x - w, 540 - y - h) / max(np.sqrt(w * h), 1),
            crowd=crowd,
            near=sum(support) / max(1, len(support)),
            conf=conf[0],
            rel=np.mean([z.reliable for z in boxrows]),
            det=np.mean([z.det for z in boxrows]),
            anchor=boxrows[0].reliable,
            span=min(30, len(path)),
            size=np.log(w * h),
        )

    @lru_cache(None)
    def move(k, f, g):
        x, y, w, h = by[k][f]
        centre = np.array([x + w / 2, y + h / 2])
        inner = np.stack(
            np.meshgrid(np.linspace(-0.32, 0.32, 5), np.linspace(-0.32, 0.32, 5)),
            axis=-1,
        ).reshape(-1, 2)
        ring = np.asarray(
            [
                (a, b)
                for a in (-1, -0.5, 0, 0.5, 1)
                for b in (-1, -0.5, 0, 0.5, 1)
                if max(abs(a), abs(b)) == 1
            ]
        )
        points = (centre + np.vstack([inner, ring]) * [w, h]).astype("float32")
        cfg = dict(
            winSize=(15, 15), maxLevel=3, criteria=(3, 20, 0.03), minEigThreshold=0.0001
        )
        start, finish = frame(f), frame(g)
        out, ok, err = cv2.calcOpticalFlowPyrLK(start, finish, points, None, **cfg)
        back, valid, _ = cv2.calcOpticalFlowPyrLK(finish, start, out, None, **cfg)
        fb = np.linalg.norm(back - points, axis=1)

        def inside(p):
            return (
                (p[:, 0] >= 0) & (p[:, 0] < r.width) & (p[:, 1] >= 0) & (p[:, 1] < 540)
            )

        good = (
            (ok.ravel() == 1)
            & (valid.ravel() == 1)
            & inside(points)
            & inside(out)
            & (fb <= 1.5)
            & (err.ravel() <= 24)
        )
        valid_obj = good[:25]
        n = valid_obj.sum()
        delta = out - points
        flow = np.median(delta[:25][valid_obj], axis=0) if n >= 4 else np.zeros(2)
        bg = np.median(delta[25:][good[25:]], axis=0) if good[25:].sum() >= 4 else flow
        return (
            out[:25][valid_obj],
            centre + flow,
            n / 25,
            np.linalg.norm(flow - bg) / np.sqrt(w * h),
            np.median(fb[:25][valid_obj]) if n else 2.0,
        )

    def flow(k, f, j, g):
        pts, where, coverage, relative, err = move(k, f, g)
        target = by[j][g]
        x, y, w, h = target

        def landed(b):
            return (((pts >= b[:2]) & (pts <= b[:2] + b[2:])).all(axis=1)).sum() / 25

        hit = landed(target)
        others = raw[g]
        alt = max(
            (
                landed(b[2:6])
                for b in others
                if b[1] != j
                and np.linalg.norm(b[2:4] + b[4:6] / 2 - where) < max(b[4], b[5])
            ),
            default=0.0,
        )
        res = np.linalg.norm(where - [x + w / 2, y + h / 2]) / np.sqrt(w * h)
        return np.array(
            [
                coverage,
                hit,
                hit - alt,
                min(res, 4) if coverage >= 0.16 else 4,
                min(relative, 4),
                err,
            ]
        )

    return by, end, flow


def compute(base, t):
    edges = []
    anchors = []
    for r in t["roster"].itertuples():
        v = t["attributes"].query("seq==@r.seq").sort_values("start")
        if not len(v):
            continue
        by, end, flow = image_info(base, r, t)
        for side, values in [("head", v.new), ("tail", v.old)]:
            for k in sorted(set(values)):
                anchors.append(
                    dict(seq=r.seq, track=k, side=side, **end(k, side == "head"))
                )
        for row in v.itertuples():
            a, b = row.old, row.new
            i, j = max(by[a]), min(by[b])
            ok = 0 < j - i <= 31
            val = np.array([0, 0, 0, 4, 0, 2.0])
            if ok:
                x = flow(a, i, b, j)
                y = flow(b, j, a, i)
                val = np.r_[np.minimum(x[:3], y[:3]), np.maximum(x[3:], y[3:])]
            edges.append(
                dict(
                    seq=r.seq,
                    start=row.start,
                    new=b,
                    old=a,
                    gap=j - i - 1,
                    ordered=ok,
                    **dict(
                        zip(
                            ["coverage", "hit", "margin", "residual", "relative", "fb"],
                            val,
                        )
                    ),
                )
            )
        print(r.seq, len(v), flush=True)
    out = pd.DataFrame(edges)
    require(
        len(t["attributes"]) == len(out) and not out.duplicated(PAIR).any(),
        "Edge mismatch",
    )
    return dict(points=out, anchors=pd.DataFrame(anchors))


def extract(base, part):
    if part == "history":
        for i, mod in OLD.items():
            source = base.parent / f"node{i}"
            seal(compute(source, mod.frozen(source)), base / f"evidence{i}")
    else:
        seal(
            compute(base, read_locked(base / "locked", base / "locked")),
            base / "evidence22",
        )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--part", choices=["history", "new"], required=True)
    args = p.parse_args()
    extract(args.base, args.part)
