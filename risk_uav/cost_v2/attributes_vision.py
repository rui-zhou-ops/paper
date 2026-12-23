"""No reference input. Recheck individual endpoints at a second scale."""

from collections import defaultdict
import argparse
import hashlib
import os
from pathlib import Path

if __name__ == "__main__":
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    os.environ["OMP_NUM_THREADS"] = os.environ["MKL_NUM_THREADS"] = "1"
    import torch

import numpy as np
from new_tracks import VIDEOS as NODE13, WEIGHT
from attributes_front import NODE14, NODE15, VIDEOS

CATEGORIES = (2, 5, 7)
EXCLUDE = ("M02", "M07", "M10", "M11")
SOURCES = {13: NODE13, 14: NODE14, 15: NODE15, 16: VIDEOS}
TRAIN = {
    s: n
    for num, seqs in SOURCES.items()
    if num != 16
    for s, n in seqs.items()
    if not s.startswith(EXCLUDE)
}


def patch(im, row, wide=False):
    import cv2

    x, y, w, h = row[2:6]
    side = max(80, round(4 * max(w, h))) * (2 if wide else 1)
    a, b = round(x + w / 2 - side / 2), round(y + h / 2 - side / 2)
    size = 448 if wide else 224
    scale = size / side
    target = np.array([x - a, y - b, x + w - a, y + h - b]) * scale
    src = cv2.warpAffine(
        im,
        np.float32([[scale, 0, -a * scale], [0, scale, -b * scale]]),
        (size, size),
        borderValue=(114, 114, 114),
    )
    return src, target


def attributes(im, row):
    import cv2

    x, y, w, h = row[2:6]
    left, top = np.floor([x + 0.2 * w, y + 0.2 * h]).astype(int).clip(min=0)
    r, b = np.ceil([x + 0.8 * w, y + 0.8 * h]).astype(int)
    a = im[top : max(0, b), left : max(0, r)]
    if a.size == 0:
        raise ValueError("Off-screen observation")
    small = cv2.resize(a, (24, 24), interpolation=cv2.INTER_LINEAR)
    lab = cv2.cvtColor(small.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    colour = np.median(lab, axis=(0, 1))
    pattern = lab.reshape(3, 8, 3, 8, 3).mean(axis=(1, 3))
    pattern -= pattern.mean(axis=(0, 1))
    l = lab[:, :, 0]
    mag, angle = cv2.cartToPolar(cv2.Sobel(l, -1, 1, 0), cv2.Sobel(l, -1, 0, 1))
    hist = np.bincount(
        ((angle.ravel() * 8 / np.pi).astype(int) % 8), mag.ravel(), minlength=8
    )
    hist /= max(hist.sum(), 1e-6)
    return np.r_[colour, pattern.ravel(), hist]


def vote(box, pred):
    if not len(pred):
        return np.zeros(3)
    wh = np.maximum(
        0, np.minimum(pred[:, 2:4], box[2:]) - np.maximum(pred[:, :2], box[:2])
    )
    area = wh.prod(axis=1)
    union = (
        (box[2:] - box[:2]).prod() + (pred[:, 2:4] - pred[:, :2]).prod(axis=1) - area
    )
    iou = area / np.maximum(union, 1e-6)
    j = int(iou.argmax())
    return (
        (np.array(CATEGORIES) == int(pred[j, 5])) * pred[j, 4] * float(iou[j] >= 0.40)
    )


def batch(model, jobs, output):
    if not jobs:
        return
    result = model.predict(
        [v[0] for v in jobs],
        imgsz=jobs[0][0].shape[0],
        rect=False,
        conf=0.10,
        iou=0.70,
        classes=list(CATEGORIES),
        agnostic_nms=True,
        device=0,
        half=False,
        verbose=False,
        save=False,
    )
    for (_, box, row, feat), pred in zip(jobs, result, strict=True):
        output.append(np.r_[row[:6], vote(box, pred.boxes.data.cpu().numpy()), feat])
    jobs.clear()


def sequence(root, s, n, model, out, wide=False, *, frames_root=None):
    import cv2

    path = root / "front" / s
    tracks = defaultdict(list)
    for row in np.loadtxt(path / "sort.txt", delimiter=",", ndmin=2):
        tracks[int(row[1])].append(row)
    request = defaultdict(list)
    for tr in tracks.values():
        m = min(5, len(tr)) - 1
        indices = {0, m // 2, m, len(tr) - 1, len(tr) - 1 - m // 2, len(tr) - 1 - m}
        for j in sorted(indices):
            request[int(tr[j][0])].append(tr[j])
    frames_hash = hashlib.sha256()
    output, jobs = [], []
    camera = np.zeros((n + 1, 3))
    prev = None
    for t in range(1, n + 1):
        buf = ((frames_root or root / "frames") / s / f"img{t:06d}.jpg").read_bytes()
        frames_hash.update(buf)
        im = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
        gray = cv2.resize(
            cv2.cvtColor(im, cv2.COLOR_BGR2GRAY),
            (384, 216),
            interpolation=cv2.INTER_AREA,
        )
        z = gray.astype(np.float32)
        if prev is None:
            window = cv2.createHanningWindow((384, 216), cv2.CV_32F)
        else:
            # phaseCorrelate applies the window in-place in some OpenCV builds.
            (dx, dy), response = cv2.phaseCorrelate(prev, z.copy(), window)
            shift = np.array([dx * im.shape[1] / 384, dy * im.shape[0] / 216])
            valid = np.linalg.norm(shift) < 35 and response >= 0.12
            camera[t, :2] = camera[t - 1, :2] + (shift if valid else 0.0)
            camera[t, 2] = float(valid)
        prev = z
        for row in request[t]:
            jobs.append((*patch(im, row, wide), row, attributes(im, row)))
            if len(jobs) == 64:
                batch(model, jobs, output)
    batch(model, jobs, output)
    if frames_hash.hexdigest() != (path / "frames.sha256").read_text():
        raise ValueError("Source frames changed")
    with (out / (s + ".npz")).open("xb") as f:
        np.savez_compressed(
            f,
            views=np.array(output),
            camera=camera,
            frames=frames_hash.hexdigest(),
            sort=hashlib.sha256((path / "sort.txt").read_bytes()).hexdigest(),
        )
    print(s, n, len(output), round(camera[:, 2].mean(), 3), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "weights", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--sequence", nargs="+")
    p.add_argument(
        "--wide",
        action="store_true",
        help="Post-hoc double context at unchanged object scale",
    )
    a = p.parse_args()
    if hashlib.sha256(a.weights.read_bytes()).hexdigest() != WEIGHT:
        raise ValueError("Wrong weights")
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    import cv2
    import ultralytics

    if ultralytics.__version__ != "8.4.2":
        raise ValueError("Expected 8.4.2")
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    model = ultralytics.YOLO(str(a.weights))
    a.out.mkdir(parents=True, exist_ok=True)
    choices = list(TRAIN) + ["M0704"] + list(VIDEOS)
    for s in a.sequence or choices:
        if s not in choices:
            raise ValueError("Unplanned sequence")
        num, n = next((k, v[s]) for k, v in SOURCES.items() if s in v)
        sequence(a.root / ("node" + str(num)), s, n, model, a.out, a.wide)
