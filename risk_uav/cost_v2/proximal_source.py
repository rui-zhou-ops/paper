"""Node 22 disjoint camera identifiers. Extract images and labels in separate passes."""

from pathlib import Path
from argparse import ArgumentParser
from reliability_front import Source, process
from reliability_source import Checked as Previous, extract

PUBLIC = Path(__file__).parent / "results/proximal"
VIDEOS = dict(
    uav0000326_01035_v=369,
    uav0000309_00000_v=403,
    uav0000143_02250_v=261,
)


class Checked(Previous):
    def __init__(self, base):
        super().__init__(base, manifest_path=PUBLIC / "members.csv", videos=VIDEOS)


def run(base, s, weights):
    source = Source(base)
    process(base, source, s, weights, VIDEOS)
    (base / "front" / s / "original.sha256").write_text(
        source.raw.hexdigest(), encoding="ascii"
    )


if __name__ == "__main__":
    import sys

    if "--zip" in sys.argv:
        extract(VIDEOS)
    else:
        p = ArgumentParser(description=__doc__)
        p.add_argument("--base", type=Path, required=True)
        p.add_argument("--weights", type=Path, required=True)
        a = p.parse_args()
        for s in VIDEOS:
            run(a.base, s, a.weights)
