"""VisDrone working copies only. No reference annotation access."""

from pathlib import Path
from zipfile import ZipFile
from argparse import ArgumentParser
import hashlib
import os

PIN = "e53571990dfc79229e0a8ae10264bc4fa604a027c44b06e3a097417e4fa55705"
VIDEOS = dict(
    uav0000086_00000_v=464,
    uav0000117_02622_v=349,
    uav0000137_00458_v=233,
    uav0000182_00000_v=363,
    uav0000268_05773_v=978,
    uav0000305_00000_v=184,
    uav0000339_00001_v=275,
)
ROOT = "VisDrone2019-MOT-val"


def check(archive):
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != PIN:
            raise ValueError("Wrong VisDrone2019-MOT validation archive")


def resize(z, s, t):
    import cv2
    import numpy as np

    raw = z.read(f"{ROOT}/sequences/{s}/{t:07d}.jpg")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    h, w = im.shape[:2]
    width = round(540 * w / h)
    scaled = cv2.resize(im, (width, 540), interpolation=cv2.INTER_AREA)
    ok, jpeg = cv2.imencode(".jpg", scaled, [cv2.IMWRITE_JPEG_QUALITY, 97])
    if not ok:
        raise ValueError("JPEG write")
    return jpeg.tobytes(), (w, h, width)


def process(base, z, s, weights, videos=VIDEOS):
    os.environ.update(
        MKL_THREADING_LAYER="SEQUENTIAL",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        YOLO_CONFIG_DIR=str(base.resolve()),
        YOLO_AUTOINSTALL="false",
        YOLO_OFFLINE="true",
    )
    import torch
    import cv2
    from new_tracks import run
    from attributes_vision import sequence

    cv2.setNumThreads(1)
    dest = base / "frames" / s
    dest.mkdir(parents=True, exist_ok=False)
    dims = set()
    for t in range(1, videos[s] + 1):
        data, shape = resize(z, s, t)
        dims.add(shape)
        (dest / f"img{t:06d}.jpg").write_bytes(data)
    if len(dims) != 1:
        raise ValueError("Changing video size")
    w, h, width = dims.pop()
    print(s, w, h, width, flush=True)
    out = base / "front"
    run(base / "frames", weights, out, [s], videos, {s: width})
    (out / s / "width.txt").write_text(str(width), encoding="ascii")
    (out / s / "size.txt").write_text(f"{w} {h}", encoding="ascii")
    import ultralytics

    views = base / "views"
    views.mkdir(exist_ok=True)
    sequence(base, s, videos[s], ultralytics.YOLO(str(weights)), views)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "archive", "weights"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--sequences", choices=list(VIDEOS), nargs="+", default=list(VIDEOS))
    a = p.parse_args()
    check(a.archive)
    with ZipFile(a.archive) as z:
        for s in a.sequences:
            process(a.base, z, s, a.weights)
