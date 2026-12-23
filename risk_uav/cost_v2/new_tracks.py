"""Node 13: label-free video processing. Takes a local UAVDT frame tree."""

import argparse
import hashlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    import torch

import numpy as np
from scipy.optimize import linear_sum_assignment

from context import iou

VIDEOS = dict(
    M0101=407, M0301=325, M0501=352, M0901=1906, M0902=384, M1201=1197, M1202=472
)
WEIGHT = "85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5"


class Track:
    """Constant-velocity filter in center/width/height coordinates."""

    F = np.eye(8) + np.eye(8, k=4)
    H = np.eye(4, 8)
    Q = np.diag([1, 1, 0.5, 0.5, 0.25, 0.25, 0.05, 0.05])
    R = np.diag([4, 4, 9, 9])

    def __init__(self, key, z):
        self.key = key
        self.x = np.r_[z, np.zeros(4)]
        self.P = np.diag([10.0] * 4 + [100.0] * 4)
        self.miss, self.hits = 0, 1

    def predict(self):
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.miss += 1
        return self.box()

    def box(self):
        wh = np.maximum(self.x[2:4], 1.0)
        return np.r_[self.x[:2] - wh / 2, wh]

    def update(self, z):
        gain = np.linalg.solve(self.P[:4, :4] + self.R, self.P[:4, :]).T
        self.x += gain @ (z - self.x[:4])
        self.P = (np.eye(8) - gain @ self.H) @ self.P
        self.miss = 0
        self.hits += 1


class Tracker:
    def __init__(self):
        self.active = []
        self.last = 0

    def step(self, boxes):
        centers = boxes.copy()
        centers[:, :2] += centers[:, 2:] / 2
        used = set()
        predictions = np.array([t.predict() for t in self.active])
        if len(self.active) and len(boxes):
            # context.iou expects frame and track columns before the box.
            overlap = iou(
                np.pad(predictions, ((0, 0), (2, 0))), np.pad(boxes, ((0, 0), (2, 0)))
            )
            rows, cols = linear_sum_assignment(-overlap)
            for r, c in zip(rows, cols):
                if overlap[r, c] >= 0.30:
                    self.active[r].update(centers[c])
                    used.add(c)
        self.active = [t for t in self.active if t.miss <= 1]
        for i, z in enumerate(centers):
            if i not in used:
                self.last += 1
                self.active.append(Track(self.last, z))
        return [
            (t.key, *t.box(), 1.0) for t in self.active if not t.miss and t.hits >= 3
        ]


def write_rows(path, rows):
    with path.open("x", encoding="utf8", newline="\n") as f:
        for t, k, x, y, w, h, score in rows:
            f.write(f"{t},{int(k)},{x:.6f},{y:.6f},{w:.6f},{h:.6f},{score:.6f}\n")


def run(
    root,
    weights,
    out,
    sequences,
    videos=VIDEOS,
    widths=None,
    *,
    resolution=1024,
    minimum=0.30,
):
    if hashlib.sha256(weights.read_bytes()).hexdigest() != WEIGHT:
        raise ValueError("Expected pinned YOLO11s checkpoint")
    (out / "config").mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(out.resolve() / "config")
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ["YOLO_OFFLINE"] = "true"
    import cv2
    import torch
    import ultralytics
    import yaml
    from ultralytics.trackers.byte_tracker import BYTETracker

    sys.path.insert(
        0, str(Path(__file__).resolve().parents[2] / "uavdt_pilot" / "bytetrack_8_4_2")
    )
    from run_bytetrack import DetectionBatch

    if ultralytics.__version__ != "8.4.2":
        raise ValueError("Use ultralytics 8.4.2")
    cfg = Path(ultralytics.__file__).parent / "cfg/trackers/bytetrack.yaml"
    args = SimpleNamespace(**yaml.safe_load(cfg.read_text(encoding="utf8")))
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    model = ultralytics.YOLO(str(weights))
    for seq in sequences:
        files = [root / seq / f"img{i:06d}.jpg" for i in range(1, videos[seq] + 1)]
        width = widths[seq] if widths is not None else (960 if seq == "M0901" else 1024)
        if not all(f.is_file() for f in files):
            raise FileNotFoundError(f"Missing frames for {seq}")
        folder = out / seq
        folder.mkdir(parents=True, exist_ok=True)
        if any(folder.iterdir()):
            raise FileExistsError(f"Nonempty output for {seq}")
        tracker = Tracker()
        byte = BYTETracker(args, frame_rate=30)
        det, sort, other = [], [], []
        digest = hashlib.sha256()
        for start in range(0, len(files), 8):
            images = []
            for f in files[start : start + 8]:
                buf = f.read_bytes()
                digest.update(buf)
                im = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
                if im is None or im.shape != (540, width, 3):
                    raise ValueError(f"Invalid frame {f.name} in {seq}")
                images.append(im)
            outputs = model.predict(
                images,
                imgsz=resolution,
                rect=True,
                conf=0.10,
                iou=0.70,
                classes=[2, 5, 7],
                agnostic_nms=True,
                device=0,
                half=False,
                verbose=False,
                save=False,
            )
            for t, result in enumerate(outputs, start + 1):
                raw = result.boxes.data.cpu().numpy()[:, :5].astype(float)
                raw[:, 2:4] -= raw[:, :2]
                det.extend((t, -1, *r) for r in raw)
                sort.extend(
                    (t, *r) for r in tracker.step(raw[raw[:, 4] >= minimum, :4])
                )
                raw[:, :2] += raw[:, 2:4] / 2
                for x, y, r, b, k, s, _, _ in byte.update(DetectionBatch(raw)):
                    other.append((t, k, x, y, r - x, b - y, s))
        for name, records in [("detections", det), ("sort", sort), ("byte", other)]:
            write_rows(folder / (name + ".txt"), records)
        (folder / "frames.sha256").write_text(digest.hexdigest(), encoding="ascii")
        print(seq, len(files), len(det), len(sort), len(other), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--sequence", nargs="+", choices=list(VIDEOS), default=list(VIDEOS))
    a = p.parse_args()
    run(a.frames, a.weights, a.out, a.sequence)
