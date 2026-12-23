"""Node 21 disjoint camera identifiers. Extract images and labels in separate passes."""

from pathlib import Path
from argparse import ArgumentParser
from reliability_front import Source, process
from reliability_source import Checked as Previous, extract

PUBLIC = Path(__file__).parent / "results/effort"
VIDEOS = dict(
    uav0000013_00000_v=269,
    uav0000071_03240_v=181,
    uav0000138_00000_v=213,
    uav0000079_00480_v=361,
    uav0000360_00001_v=421,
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
