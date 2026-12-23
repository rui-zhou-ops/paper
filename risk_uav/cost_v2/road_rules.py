"""Offline, label-free counterfactuals on registered track endpoints."""

import argparse
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
from scipy.spatial import cKDTree
import numpy as np
import pandas as pd

from road_map import FLOW, PARK, MEDIAN, SOLID
from road_register import ANCHORS, STEP, roster, sha256

SHIFTS = {
    "centre": (0, 0),
    "left": (-5, 0),
    "right": (5, 0),
    "up": (0, -5),
    "down": (0, 5),
}
CUES = ["park", "reverse", "solid", "median"]
RULES = ["static", "opposite_map", *CUES, "roads", "all"]


class Camera:
    def __init__(self, folder, r, anchor=None):
        with np.load(folder / (r.seq + ".npz"), allow_pickle=False) as d:
            if (
                d["source"] != r.frames_sha256
                or d["tracks"] != r.sort_sha256
                or d["anchor"] != (anchor if anchor is not None else ANCHORS[r.seq])
            ):
                raise ValueError("Incompatible registration")
            self.attempted = d["attempted"].tolist()
            records = d["records"]
            self.quality = dict(
                keys=len(self.attempted),
                accepted=len(records),
                median_check_px=np.median(records[:, 1]),
            )
            points = d["points"]
            self.maps = {
                int(t): (
                    np.array(items).reshape(3, 3),
                    cKDTree(points[points[:, 0] == t, 1:]),
                )
                for t, _, _, *items in records
            }

    def project(self, row):
        t, k, x, y, w, h = row[:6]
        a = int(t)
        if a in self.maps:
            keys = [a]
        else:
            j = np.searchsorted(self.attempted, a)
            if j == 0 or j >= len(self.attempted):
                return
            keys = self.attempted[j - 1 : j + 1]
            if keys[1] - keys[0] > STEP or not all(k in self.maps for k in keys):
                return
        pts = np.array(
            [
                [x + 0.5 * w, y + 0.7 * h, 1],
                [x, y, 1],
                [x + w, y + h, 1],
                [x + w, y, 1],
                [x, y + h, 1],
            ]
        )
        projections = []
        for k in keys:
            H, tree = self.maps[k]
            z = pts @ H.T
            if np.min(z[:, 2]) <= 0.01:
                return
            b = z[:, :2] / z[:, 2, None]
            if tree.query(b[0], k=3)[0][-1] > 175:
                return
            projections.append(b)
        b = projections[0]
        if len(keys) == 2:
            b = b + (projections[1] - b) * (t - keys[0]) / (keys[1] - keys[0])
        scale = (np.linalg.norm(b[1] - b[2]) + np.linalg.norm(b[3] - b[4])) / 2
        if not 0.35 <= scale / np.hypot(w, h) <= 3:
            return
        return b[0], max(8.0, scale)


def geometry(folder, camera, r, pairs):
    path = folder / r.seq / "sort.txt"
    if sha256(path.read_bytes()).hexdigest() != r.sort_sha256:
        raise ValueError("Input change")
    obs = defaultdict(list)
    for row in np.loadtxt(path, delimiter=","):
        obs[int(row[1])].append(row)
    times = {k: [v[0] for v in z] for k, z in obs.items()}

    @lru_cache(None)
    def measure(k, j):
        return camera.project(obs[k][j])

    @lru_cache(None)
    def endpoint(k, j, sign):
        point = measure(k, j)
        if point is None:
            return
        last = max(0, min(len(obs[k]) - 1, j + sign * 4))
        other = measure(k, last)
        slow = False
        if abs(j - last) >= 2 and other is not None:
            slow = np.linalg.norm(point[0] - other[0]) <= 0.15 * point[1]
        return *point, slow

    for row in pairs.itertuples():
        i = int(np.searchsorted(times[row.old], row.start)) - 1
        if (
            i < 4
            or times[row.new][0] != row.start
            or not 1 <= row.start - times[row.old][i] <= 31
        ):
            raise ValueError("Pair outside frozen event")
        a = endpoint(row.old, i, -1)
        b = endpoint(row.new, 0, 1)
        if a is None or b is None:
            yield None
        else:
            yield a[0], b[0], (a[1] + b[1]) / 2, bool(a[2] and b[2])


def segment(a, b, line):
    x, y, u, v, *rest = line
    dx, dy = u - x, v - y
    length = np.hypot(dx, dy)
    ex, ey = dx / length, dy / length
    t = ((a[0] - x) * ex + (a[1] - y) * ey) / length
    z = ((b[0] - x) * ex + (b[1] - y) * ey) / length
    if min(t, z) < 0 or max(t, z) > 1:
        return
    da = (a[1] - y) * ex - (a[0] - x) * ey
    db = (b[1] - y) * ex - (b[0] - x) * ey
    if len(rest) == 1:
        if max(abs(da), abs(db)) > rest[0]:
            return
    else:
        if (
            abs(da) > rest[0] * (1 - t) + rest[1] * t
            or abs(db) > rest[0] * (1 - z) + rest[1] * z
        ):
            return
    return (z - t) * length, da, db


def cross(a, b, scale, lines):
    eligible = False
    for line in lines:
        m = segment(a, b, line)
        if m is None:
            continue
        eligible = True
        _, p, q = m
        if p * q < 0 and min(abs(p), abs(q)) > 0.18 * scale:
            return True, True
    return eligible, False


def inside(point, polygon):
    x, y = point
    hits = 0
    for (a, b), (u, v) in zip(polygon, polygon[1:] + polygon[:1]):
        if (b > y) != (v > y) and x < a + (y - b) * (u - a) / (v - b):
            hits += 1
    return bool(hits % 2)


def apply(seq, item, shift):
    if item is None:
        return [False] * 4 + [0] * len(RULES)
    a, b, scale, slow = item
    a = a - shift
    b = b - shift
    dist = np.linalg.norm(a - b) / scale
    static = (1 if dist <= 0.25 else (-1 if dist > 0.60 else 0)) if slow else 0
    zone = any(inside(a, z) and inside(b, z) for z in PARK.get(seq, []))
    park = static if zone else 0
    travel = [p[0] for seg in FLOW[seq] if (p := segment(a, b, seg)) is not None]
    flow = len(travel) == 1
    rev = flow and travel[0] < -0.4 * scale
    opposite = flow and travel[0] > 0.4 * scale
    line, solid = cross(a, b, scale, SOLID[seq])
    div, median = cross(a, b, scale, MEDIAN[seq])
    roads = -int(rev or solid or median)
    return [
        zone,
        flow,
        line,
        div,
        static,
        -int(opposite),
        park,
        -int(rev),
        -int(solid),
        -int(median),
        roads,
        roads if roads else park,
    ]


def signals(root, camera_path, scores):
    outputs = []
    reg = []
    for r in roster().itertuples():
        subset = scores[scores.seq.eq(r.seq)].reset_index(drop=True)
        cam = Camera(camera_path, r)
        pos = list(geometry(root / f"node{r.node}/front", cam, r, subset))
        mapped = [p is not None for p in pos]
        reg.append(
            dict(
                seq=r.seq,
                frames=r.frames,
                events=r.events,
                edges=len(pos),
                mapped=sum(mapped),
                **cam.quality,
            )
        )
        for name, delta in SHIFTS.items():
            columns = ["zone", "flow", "line", "div", *RULES]
            v = pd.DataFrame([apply(r.seq, p, delta) for p in pos], columns=columns)
            outputs.append(
                pd.concat([subset, v], axis=1).assign(shift=name, mapped=mapped)
            )
    return pd.concat(outputs, ignore_index=True), pd.DataFrame(reg)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "camera", "scores", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(exist_ok=False)
    v, c = signals(
        a.root, a.camera, pd.read_csv(a.scores, float_precision="round_trip")
    )
    v.to_csv(a.out / "roads.csv", index=False, mode="x")
    c.to_csv(a.out / "coverage.csv", index=False, mode="x")
    print(c.to_string(index=False))
