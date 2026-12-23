"""Node 20 disjoint camera identifiers. Extract images and labels in separate passes."""

from pathlib import Path
from argparse import ArgumentParser
from reliability_front import Source, process
from reliability_source import Checked as Previous, extract

PUBLIC = Path(__file__).parent / "results/multiframe"
VIDEOS = dict(
    uav0000222_03150_v=421,
    uav0000329_04715_v=196,
    uav0000140_01590_v=256,
    uav0000342_04692_v=277,
    uav0000323_01173_v=426,
    uav0000308_00000_v=230,
    uav0000072_05448_v=217,
    uav0000218_00001_v=225,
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
