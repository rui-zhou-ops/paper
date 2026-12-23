"""Generate the node 14 tracks without reference data, with the node 13 detector."""

from pathlib import Path
import argparse
import os

if __name__ == "__main__":
    for name in ("MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import torch

VIDEOS = {
    "M0201": 1076,
    "M0202": 291,
    "M0401": 613,
    "M0603": 2035,
    "M0604": 1079,
    "M0702": 777,
    "M0703": 683,
    "M1002": 660,
    "M1003": 1346,
    "M1102": 967,
    "M1304": 1550,
    "M1305": 600,
}

def generate(videos, description):
    from PIL import Image
    from new_tracks import run

    p = argparse.ArgumentParser(description=description)
    p.add_argument("--frames", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--sequence", nargs="+", choices=list(videos), default=list(videos))
    a = p.parse_args()
    widths = {}
    for s in a.sequence:
        with Image.open(a.frames / s / "img000001.jpg") as im:
            widths[s] = im.width
    run(a.frames, a.weights, a.out, a.sequence, videos, widths)
    for s in a.sequence:
        (a.out / s / "width.txt").write_text(str(widths[s]), encoding="ascii")


if __name__ == "__main__":
    generate(VIDEOS, __doc__)
