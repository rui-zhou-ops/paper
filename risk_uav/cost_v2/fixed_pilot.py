"""Urban Tracker transfer. No call to test labels in prepare or predict."""

import os
from pathlib import Path
import argparse
import json
import hashlib

for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
os.environ.update(
    MKL_THREADING_LAYER="SEQUENTIAL", YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false"
)

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parents[1] / "private_review"
SOURCES = LOCAL / "fixed_intersection_pilot" / "sources"
HISTORY = LOCAL / "2026-12-23"
BASE = HISTORY / "fixed_intersection_pilot"
DATA = {
    "sherbrooke": (2754, 3754, "avi", 800, 600),
    "rene": (7200, 8200, "mov", 1280, 720),
}
VIDEOS = {"fix_" + s: b - a + 1 for s, (a, b, *_) in DATA.items()}
PINS = {
    "rene_annotations.zip": "77cb07acbaf301fbc1fbacab1eef291e544dd05a8629f2a416ba257fe1d0a2db",
    "rene_mask.png": "ba10a00045bcf18a3a05b8d0f772eea7dbbb5120c1d6024d2fc8fc9dfc397289",
    "rene_video.mov": "cde5eca7ae6aa8c77fec82280148e67e79ad47cbf53ab0cc3396930b353140a9",
    "sherbrooke_annotations.zip": "7d7e12020ec5b17f5bbb35e1de3bb0ec67c9efccbe7fe7e4a3c04af5ddce83fd",
    "sherbrooke_mask.png": "674f360b6341a3e34e5e03f3974c140bd105d8ed86b10e8fda886e3d5ae5944f",
    "sherbrooke_video.avi": "ead4eada5a281e6a5054ea325abe939549e6440807a27c731aa9d54a4a0b71ef",
}
WEIGHTS = HISTORY / "node13/yolo11s.pt"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def source(name):
    p = SOURCES / name
    if sha(p) != PINS[name]:
        raise ValueError("Source mismatch " + name)
    return p


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    if (BASE / "sealed.json").exists():
        raise FileExistsError("Sealed decisions already exist")
    os.environ["YOLO_CONFIG_DIR"] = str(BASE)
    import torch
    import cv2
    import numpy as np
    from new_tracks import run
    from attributes_vision import sequence
    from ultralytics import YOLO

    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    pin = BASE / "plan.sha256"
    plan = sha(HERE / "FIXED_PILOT_PLAN.md")
    if pin.exists() and pin.read_text() != plan:
        raise ValueError("Plan changed")
    if not pin.exists():
        pin.write_text(plan)
    (BASE / "views").mkdir(exist_ok=True)
    meta = {}
    for s, (start, end, ext, w, h) in DATA.items():
        seq = "fix_" + s
        video = source(s + "_video." + ext)
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS)
        dest = BASE / "frames" / seq
        dest.mkdir(parents=True, exist_ok=True)
        path = BASE / "front" / seq
        cached = (path / "frames.sha256").exists()
        width = round(540 * w / h)
        for i in range(0 if cached else end + 1):
            if i < start:
                if not cap.grab():
                    raise ValueError("Short video")
                continue
            ok, a = cap.read()
            if not ok or a.shape[:2] != (h, w):
                raise ValueError("Video alignment")
            im = cv2.resize(a, (width, 540), interpolation=cv2.INTER_AREA)
            ok, data = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 97])
            if not ok:
                raise ValueError("Encoding")
            (dest / f"img{i-start+1:06d}.jpg").write_bytes(data.tobytes())
        cap.release()
        front = BASE / "front"
        if not cached:
            run(BASE / "frames", WEIGHTS, front, [seq], VIDEOS, {seq: width})
        if (path / "sort_full.txt").exists():
            raise FileExistsError("ROI selection already complete")
        (path / "width.txt").write_text(str(width))
        (path / "size.txt").write_text(f"{w} {h}")
        (path / "original.sha256").write_text(sha(video))
        mask = cv2.imdecode(
            np.frombuffer(source(s + "_mask.png").read_bytes(), np.uint8), 0
        )
        if mask.shape != (h, w):
            raise ValueError("Mask geometry")
        full = path / "sort_full.txt"
        (path / "sort.txt").rename(full)
        lines = full.read_bytes().splitlines(keepends=True)
        count = 0
        with (path / "sort.txt").open("xb") as f:
            for line in lines:
                x, y, dx, dy = map(float, line.split(b",")[2:6])
                u, v = (x + dx / 2) * w / width, (y + dy / 2) * h / 540
                if 0 <= u < w and 0 <= v < h and mask[int(v), int(u)] >= 128:
                    f.write(line)
                    count += 1
        meta[seq] = dict(
            fps=fps, full_rows=len(lines), roi_rows=count, frames=VIDEOS[seq]
        )
        print(seq, meta[seq], flush=True)
        sequence(BASE, seq, VIDEOS[seq], YOLO(str(WEIGHTS)), BASE / "views")
    (BASE / "media.json").write_text(json.dumps(meta, indent=2))


def predict():
    from unittest.mock import patch
    from strata import FOLD
    from proximal_freeze import run, seal, read_locked
    from proximal_evidence import compute
    from holdout_model import predict as apply_model, load_fitted

    if (BASE / "plan.sha256").read_text() != sha(HERE / "FIXED_PILOT_PLAN.md"):
        raise ValueError("Changed design")
    models = load_fitted(HISTORY / "node24/fit")
    with patch.dict(FOLD, {"fix": 0}):
        if not (BASE / "locked").exists():
            seal(run(BASE, VIDEOS), BASE / "locked")
    t = read_locked(BASE / "locked", BASE / "locked")
    if not (BASE / "evidence").exists():
        seal(compute(BASE, t), BASE / "evidence")
    t.update(read_locked(BASE / "evidence", BASE / "evidence"))
    seal(apply_model(t, models), BASE / "pred")
    receipts = {d: sha(BASE / d / "lock.json") for d in ("locked", "evidence", "pred")}
    (BASE / "sealed.json").write_text(json.dumps(receipts, indent=2))
    print(receipts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "predict"])
    stage = parser.parse_args().stage
    (prepare if stage == "prepare" else predict)()
