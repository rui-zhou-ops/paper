"""Node 17. Run the unchanged tracking and multiframe visual checks."""

import os
from pathlib import Path

VIDEOS = {"M0210": 583, "M1008": 569}

if __name__ == "__main__":
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    os.environ["OMP_NUM_THREADS"] = os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    import torch
    from argparse import ArgumentParser
    from new_tracks import run
    from attributes_vision import sequence
    from PIL import Image

    p = ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument(
        "--dense",
        action="store_true",
        help="Separate sensitivity analysis at higher resolution and recall",
    )
    a = p.parse_args()
    folder = a.folder
    src = folder / "frames"
    if a.dense:
        folder = folder / "dense"
    dest = folder / "front"
    widths = {}
    for s in VIDEOS:
        with Image.open(src / s / "img000001.jpg") as im:
            if im.size != (1024, 540):
                raise ValueError("Check image scale")
            widths[s] = im.width
    run(
        src,
        a.weights,
        dest,
        list(VIDEOS),
        VIDEOS,
        widths,
        resolution=1536 if a.dense else 1024,
        minimum=0.15 if a.dense else 0.30,
    )
    import cv2
    import ultralytics

    model = ultralytics.YOLO(str(a.weights))
    cv2.setNumThreads(1)
    out = folder / "views"
    out.mkdir(exist_ok=False)
    for s, n in VIDEOS.items():
        (dest / s / "width.txt").write_text(str(widths[s]), encoding="ascii")
        sequence(folder, s, n, model, out, frames_root=src)
