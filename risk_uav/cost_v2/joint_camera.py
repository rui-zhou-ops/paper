"""Prepare the three fixed anchor registrations per sequence from primary tracks."""

from argparse import ArgumentParser
from pathlib import Path
from types import SimpleNamespace

from joint_front import VIDEOS
from road_register import build, sha256

ANCHORS = {"M0210": [146, 292, 437], "M1008": [142, 285, 427]}


def record(root, s):
    path = root / "front" / s
    return SimpleNamespace(
        seq=s,
        frames=VIDEOS[s],
        frames_sha256=(path / "frames.sha256").read_text(),
        sort_sha256=sha256((path / "sort.txt").read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, required=True)
    a = p.parse_args()
    for s, anchors in ANCHORS.items():
        for t in anchors:
            dest = a.folder / "camera" / str(t)
            dest.mkdir(parents=True, exist_ok=False)
            build(a.folder, record(a.folder, s), dest, t)
