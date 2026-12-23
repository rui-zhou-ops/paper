"""Frame-only adapter for a pinned VisDrone source, using node 18 preprocessing."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
from unify_front import process, ROOT

TRAIN = "VisDrone2019-MOT-train"
VIDEOS = dict(
    uav0000076_00720_v=361,
    uav0000361_02323_v=219,
    uav0000124_00944_v=398,
    uav0000150_02310_v=348,
    uav0000366_00001_v=296,
    uav0000363_00001_v=462,
    uav0000295_02300_v=346,
    uav0000145_00000_v=307,
)


class Source:
    def __init__(self, base):
        self.base = base
        self.raw = sha256()

    def read(self, path):
        if not path.startswith(ROOT + "/sequences/") or not path.endswith(".jpg"):
            raise ValueError("Frame only")
        data = (
            self.base / "archive" / TRAIN / path.removeprefix(ROOT + "/")
        ).read_bytes()
        self.raw.update(data)
        return data


def run(base, s, weights):
    source = Source(base)
    process(base, source, s, weights, VIDEOS)
    (base / "front" / s / "original.sha256").write_text(
        source.raw.hexdigest(), encoding="ascii"
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--sequences", nargs="+", choices=VIDEOS, default=list(VIDEOS))
    a = p.parse_args()
    for s in a.sequences:
        run(a.base, s, a.weights)
